"""Cuts long sleeps short and moves the clock forward by the same time.
The kernel asks this program before each sleep of the unknown code."""
import ctypes, fcntl, os, socket, struct, threading, time
libc = ctypes.CDLL(None, use_errno=True)
LONG = 2.0  # seconds


def install(sock):
    """In the child, after it lost its rights: hand over the list of sleeps."""
    op = lambda code, jt, jf, k: struct.pack("HBBI", code, jt, jf, k)
    prog = b"".join([op(0x20, 0, 0, 4), op(0x15, 0, 4, 0xC000003E), op(0x20, 0, 0, 0),
                     op(0x15, 1, 0, 35), op(0x15, 0, 1, 230), op(0x06, 0, 0, 0x7FC00000), op(0x06, 0, 0, 0x7FFF0000)])
    buf = ctypes.create_string_buffer(prog, len(prog))
    fd = libc.syscall(317, 1, 8, struct.pack("HxxxxxxQ", len(prog) // 8, ctypes.addressof(buf)))
    if fd < 0:
        raise OSError(ctypes.get_errno(), "seccomp")
    socket.send_fds(sock, [b"x"], [fd])
    os.close(fd)


class Clock(threading.Thread):
    def __init__(self, fd, most=400 * 86400):
        super().__init__(daemon=True)
        self.fd, self.left, self.skipped = fd, most, 0

    def run(self):
        while True:
            b = bytearray(80)
            try:
                fcntl.ioctl(self.fd, 0xC0502100, b)
            except OSError as e:
                if e.errno == 2:
                    continue
                return
            who, pid, _, nr = struct.unpack_from("QIIi", b)
            args = struct.unpack_from("6Q", b, 32)
            flags = 1  # let the kernel do it
            try:
                clock, absolute, where = (args[0], args[1] & 1, args[2]) if nr == 230 else (1, 0, args[0])
                with open(f"/proc/{pid}/mem", "rb", 0) as m:
                    m.seek(where)
                    s, n = struct.unpack("qq", m.read(16))
                wait = s + n / 1e9 - (time.clock_gettime(int(clock)) if absolute else 0)
                if LONG < wait <= self.left:
                    time.clock_settime(time.CLOCK_REALTIME, time.time() + wait)
                    self.left -= wait
                    self.skipped += wait
                    flags = 0
            except (OSError, struct.error, ValueError, OverflowError):
                pass
            try:
                fcntl.ioctl(self.fd, 0xC0182101, bytearray(struct.pack("QqiI", who, 0, 0, flags)))
            except OSError:
                pass
