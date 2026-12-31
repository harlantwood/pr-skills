"""macOS sources for what AOS reads from /proc, statfs and SEQPACKET sockets on Linux."""

import ctypes
import errno
import fcntl
import os
import platform
import struct
from pathlib import Path

lazy import socket

LIBC = ctypes.CDLL(None, use_errno=True)
CTL_KERN, KERN_PROCARGS2 = 1, 49
PROC_PIDTBSDINFO, SZOMB = 3, 5
MNT_NOWAIT = 2
F_PREALLOCATE, F_ALLOCATEALL, F_PEOFPOSMODE = 42, 4, 3
PACKET = 1 << 20


class Process(ctypes.Structure):
    """struct proc_bsdinfo from sys/proc_info.h."""

    _fields_ = [
        ("flags", ctypes.c_uint32), ("status", ctypes.c_uint32), ("exit", ctypes.c_uint32),
        ("pid", ctypes.c_uint32), ("ppid", ctypes.c_uint32), ("ids", ctypes.c_uint32 * 7),
        ("comm", ctypes.c_char * 16), ("name", ctypes.c_char * 32), ("rest", ctypes.c_uint32 * 6),
        ("seconds", ctypes.c_uint64), ("micros", ctypes.c_uint64),
    ]


class Mount(ctypes.Structure):
    """struct statfs with 64-bit inodes from sys/mount.h."""

    _fields_ = [
        ("sizes", ctypes.c_uint32 * 2), ("counts", ctypes.c_uint64 * 5), ("ids", ctypes.c_uint32 * 6),
        ("kind", ctypes.c_char * 16), ("target", ctypes.c_char * 1024), ("source", ctypes.c_char * 1024),
        ("reserved", ctypes.c_uint32 * 8),
    ]


def fail():
    code = ctypes.get_errno() or errno.EIO
    raise OSError(code, os.strerror(code))


def boot():
    size = ctypes.c_size_t(64)
    value = ctypes.create_string_buffer(size.value)
    if LIBC.sysctlbyname(b"kern.bootsessionuuid", value, ctypes.byref(size), None, ctypes.c_size_t(0)):
        fail()
    return value.value.decode()


def process(pid):
    """Raise ProcessLookupError only when no process has this ID. A zombie still has one."""
    info = Process()
    ctypes.set_errno(0)
    size = LIBC.proc_pidinfo(ctypes.c_int(pid), PROC_PIDTBSDINFO, ctypes.c_uint64(1),
                             ctypes.byref(info), ctypes.c_int(ctypes.sizeof(info)))
    if size != ctypes.sizeof(info):
        fail()
    return info


def started(pid):
    """Microseconds since the epoch. Digits only, as `seats.gone` requires."""
    info = process(pid)
    return str(info.seconds * 1_000_000 + info.micros)


def title(pid):
    """The program name from argv[0]. It follows a changed process title, as the Linux name does."""
    mib = (ctypes.c_int * 3)(CTL_KERN, KERN_PROCARGS2, pid)
    size = ctypes.c_size_t(os.sysconf("SC_ARG_MAX"))
    data = ctypes.create_string_buffer(size.value)
    if LIBC.sysctl(mib, 3, data, ctypes.byref(size), None, ctypes.c_size_t(0)):
        return ""
    _, _, rest = data.raw[4:size.value].partition(b"\0")
    return os.path.basename(rest.lstrip(b"\0").partition(b"\0")[0].decode(errors="replace")).lstrip("-")


def parent(pid):
    """Name and parent ID, or None as the name of a zombie."""
    info = process(pid)
    if info.status == SZOMB:
        return None, info.ppid
    name = (title(pid) or info.comm.decode(errors="replace")).lower().replace(" ", "-")
    return "t3-code" if name.startswith("t3-code") else name, info.ppid


def mounts():
    # Intel Macs keep the 32-bit inode layout under the plain name.
    call = getattr(LIBC, "getfsstat$INODE64" if platform.machine() == "x86_64" else "getfsstat")
    count = call(None, 0, MNT_NOWAIT)
    if count < 0:
        fail()
    table = (Mount * (count + 16))()
    count = call(table, ctypes.c_int(ctypes.sizeof(table)), MNT_NOWAIT)
    if count < 0:
        fail()
    return {Path(os.fsdecode(m.target)): m.kind.decode() for m in table[:count]}


def allocate(fd, size):
    fcntl.fcntl(fd, F_PREALLOCATE, struct.pack("=Iiqqq", F_ALLOCATEALL, F_PEOFPOSMODE, 0, size, 0))
    os.ftruncate(fd, size)


def packets():
    """A pair that keeps message boundaries. macOS has no SEQPACKET sockets."""
    pair = socket.socketpair(type=socket.SOCK_DGRAM)
    for end in pair:
        end.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, PACKET)
        end.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * PACKET)
    return pair


def receive(channel):
    """The next packet, or nothing after the peer closed and the queue is empty.

    macOS reports a closed peer to one call only. A reader that misses that report would block forever.
    """
    while True:
        try:
            channel.getpeername()
            open_ = True
        except OSError:
            open_ = False
        channel.settimeout(0.5 if open_ else 0)
        try:
            return channel.recv(PACKET)
        except ConnectionResetError:
            continue
        except (TimeoutError, BlockingIOError):
            if not open_:
                return b""
