// One Chrome native message per process. Only the sibling app receives the PNG.
import AppKit
import Darwin
import Foundation

private let origin = "chrome-extension://dgnmjoeplpggokenmkieohkcdmkkdbpb/"
private let maxBytes = 64 * 1024 * 1024
private var now: TimeInterval { ProcessInfo.processInfo.systemUptime }

private enum Status: String, Error {
    case opened, cancelled, invalid, busy, unavailable, tooLarge = "too_large"
}

private func ready(_ fd: Int32, _ events: Int32, until deadline: TimeInterval) -> Bool {
    var pfd = pollfd(fd: fd, events: Int16(events), revents: 0)
    while now < deadline {
        let timeout = Int32(max(1, (deadline - now) * 1000))
        let result = poll(&pfd, 1, timeout)
        if result >= 0 { return result > 0 && pfd.revents & pfd.events != 0 }
        if errno != EINTR { break }
    }
    return false
}

private func readExact(_ fd: Int32, _ count: Int, until deadline: TimeInterval) throws -> Data {
    var data = Data(count: count)
    try data.withUnsafeMutableBytes { bytes in
        var offset = 0
        while offset < count {
            guard ready(fd, POLLIN, until: deadline) else { throw Status.invalid }
            let n = read(fd, bytes.baseAddress! + offset, count - offset)
            if n < 0 && (errno == EINTR || errno == EAGAIN) { continue }
            guard n > 0 else { throw Status.invalid }
            offset += n
        }
    }
    return data
}

private func writeAll(_ data: Data, to fd: Int32, until deadline: TimeInterval) throws {
    try data.withUnsafeBytes { bytes in
        var offset = 0
        while offset < bytes.count {
            guard ready(fd, POLLOUT, until: deadline) else { throw Status.unavailable }
            let n = write(fd, bytes.baseAddress! + offset, bytes.count - offset)
            if n < 0 && (errno == EINTR || errno == EAGAIN) { continue }
            guard n > 0 else { throw Status.unavailable }
            offset += n
        }
    }
}

private func receivePNG() throws -> Data {
    guard CommandLine.arguments.dropFirst().first == origin else { throw Status.invalid }
    let deadline = now + 20
    let size = try readExact(STDIN_FILENO, 4, until: deadline)
        .withUnsafeBytes { Int(UInt32(littleEndian: $0.loadUnaligned(as: UInt32.self))) }
    guard size > 0 else { throw Status.invalid }
    guard size <= maxBytes else { throw Status.tooLarge }
    let message = try readExact(STDIN_FILENO, size, until: deadline)
    // JSONSerialization also accepts UTF-16/32. A Chrome envelope is UTF-8.
    guard !message.contains(0),
          let body = try? JSONSerialization.jsonObject(with: message) as? [String: Any],
          body.count == 2, let version = body["v"] as? NSNumber,
          CFGetTypeID(version) == CFNumberGetTypeID(), !CFNumberIsFloatType(version),
          version == 1, let encoded = body["png"] as? String,
          encoded.utf8.count % 4 == 0, let png = Data(base64Encoded: encoded),
          png.base64EncodedString() == encoded else { throw Status.invalid }

    // Reject malformed envelopes before starting the app. MaskGrove checks all
    // chunks, CRCs, animation and decoding before displaying the screenshot.
    let header: [UInt8] = [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82]
    let end: [UInt8] = [0, 0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130]
    guard png.count > 57, png.starts(with: header), png.suffix(12).elementsEqual(end)
    else { throw Status.invalid }
    let (width, height) = png.withUnsafeBytes {
        (Int($0.loadUnaligned(fromByteOffset: 16, as: UInt32.self).bigEndian),
         Int($0.loadUnaligned(fromByteOffset: 20, as: UInt32.self).bigEndian))
    }
    guard width > 0, height > 0 else { throw Status.invalid }
    guard max(width, height) <= 32_768, width * height <= 25_000_000 else { throw Status.tooLarge }
    return png
}

private func executable(_ pid: pid_t) -> URL? {
    var path = [CChar](repeating: 0, count: 4 * Int(MAXPATHLEN))
    guard proc_pidpath(pid, &path, UInt32(path.count)) > 0,
          let value = String(validatingCString: path) else { return nil }
    return URL(fileURLWithPath: value).resolvingSymlinksInPath()
}

private struct Sibling {
    let bundle: URL
    let binary: URL
    let socketPath: String

    init(host: URL) throws {
        let frameworks = host.deletingLastPathComponent()
        let contents = frameworks.deletingLastPathComponent()
        bundle = contents.deletingLastPathComponent()
        binary = contents.appendingPathComponent("MacOS/MaskGrove")
        var info = stat()
        guard host.lastPathComponent == "maskgrove-chrome",
              frameworks.lastPathComponent == "Frameworks", contents.lastPathComponent == "Contents",
              bundle.pathExtension == "app", binary.resolvingSymlinksInPath() == binary,
              stat(binary.path, &info) == 0, info.st_mode & S_IFMT == S_IFREG,
              access(binary.path, X_OK) == 0 else { throw Status.unavailable }
        socketPath = "/tmp/maskgrove-chrome-\(getuid())/\(info.st_ino).sock"
    }

    private func connectOnce() throws -> Int32? {
        var address = sockaddr_un()
        address.sun_family = sa_family_t(AF_UNIX)
        address.sun_len = UInt8(MemoryLayout<sockaddr_un>.size)
        let path = Array(socketPath.utf8) + [0]
        guard path.count <= MemoryLayout.size(ofValue: address.sun_path) else {
            throw Status.unavailable
        }
        withUnsafeMutableBytes(of: &address.sun_path) { $0.copyBytes(from: path) }
        let fd = socket(AF_UNIX, SOCK_STREAM, 0)
        guard fd >= 0 else { throw Status.unavailable }
        let result = withUnsafePointer(to: &address) { ptr in
            ptr.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                Darwin.connect(fd, $0, socklen_t(MemoryLayout<sockaddr_un>.size))
            }
        }
        if result != 0 {
            let code = errno
            close(fd)
            if code == ENOENT || code == ECONNREFUSED { return nil }
            throw Status.unavailable
        }
        // Never send pixels just because a process knows the socket name.
        var pid: pid_t = 0
        var length = socklen_t(MemoryLayout.size(ofValue: pid))
        var uid: uid_t = 0
        var gid: gid_t = 0
        guard getpeereid(fd, &uid, &gid) == 0, uid == getuid(),
              getsockopt(fd, SOL_LOCAL, LOCAL_PEERPID, &pid, &length) == 0,
              pid > 0, executable(pid) == binary,
              fcntl(fd, F_SETFL, O_NONBLOCK) == 0 else {
            close(fd)
            throw Status.unavailable
        }
        NSRunningApplication(processIdentifier: pid)?.activate()
        return fd
    }

    func connect() throws -> Int32 {
        if let fd = try connectOnce() { return fd }
        let opener = Process()
        opener.executableURL = URL(fileURLWithPath: "/usr/bin/open")
        opener.arguments = ["-n", bundle.path]
        opener.standardInput = FileHandle.nullDevice
        opener.standardOutput = FileHandle.nullDevice
        opener.standardError = FileHandle.nullDevice
        try opener.run()
        let deadline = now + 12
        while now < deadline {
            Thread.sleep(forTimeInterval: 0.1)
            if let fd = try connectOnce() { return fd }
            if !opener.isRunning && opener.terminationStatus != 0 { break }
        }
        throw Status.unavailable
    }
}

private func deliver(_ png: Data) throws -> Status {
    // Serialize captures per bundle, including cold launch and confirmation.
    // The existing executable doubles as the lock inode. No file is created.
    guard let host = executable(getpid()) else { throw Status.unavailable }
    let lock = open(host.path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW)
    guard lock >= 0 else { throw Status.unavailable }
    defer { close(lock) }
    guard flock(lock, LOCK_EX | LOCK_NB) == 0 else {
        throw errno == EWOULDBLOCK ? Status.busy : Status.unavailable
    }
    let fd = try Sibling(host: host).connect()
    defer { close(fd) }
    let deadline = now + 10
    let header = withUnsafeBytes(of: UInt32(png.count).bigEndian) { Data($0) }
    try writeAll(header, to: fd, until: deadline)
    try writeAll(png, to: fd, until: deadline)
    // The app may need user confirmation before replacing a pending edit.
    let confirmation = now + 90
    var line = Data()
    while line.count < 31 {
        guard let byte = try? readExact(fd, 1, until: confirmation).first else { break }
        if byte == 10 {
            return Status(rawValue: String(decoding: line, as: UTF8.self)) ?? .unavailable
        }
        line.append(byte)
    }
    return .unavailable
}

private func handleMessage() -> Status {
    do { return try deliver(receivePNG()) }
    catch let status as Status { return status }
    catch { return .unavailable }
}

signal(SIGPIPE, SIG_IGN)
private let response = Data("{\"status\":\"\(handleMessage().rawValue)\"}".utf8)
private let prefix = withUnsafeBytes(of: UInt32(response.count).littleEndian) { Data($0) }
try? writeAll(prefix + response, to: STDOUT_FILENO, until: now + 5)
