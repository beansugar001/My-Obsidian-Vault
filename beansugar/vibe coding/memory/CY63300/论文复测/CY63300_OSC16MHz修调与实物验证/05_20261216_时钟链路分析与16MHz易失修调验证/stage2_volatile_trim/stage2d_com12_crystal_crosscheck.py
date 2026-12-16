import ctypes
import json
import pathlib
import re
import subprocess
import sys
import threading
import time
from ctypes import wintypes

sys.dont_write_bytecode = True

OPENOCD = pathlib.Path(r"D:\project\tools\xpack-openocd-0.12.0-7\bin\openocd.exe")
OUT_DIR = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_osc16_20261216\stage2_volatile_trim")
OUT_DIR.mkdir(parents=True, exist_ok=True)


class DCB(ctypes.Structure):
    _fields_ = [
        ("DCBlength", wintypes.DWORD),
        ("BaudRate", wintypes.DWORD),
        ("fBinary", wintypes.DWORD, 1),
        ("fParity", wintypes.DWORD, 1),
        ("fOutxCtsFlow", wintypes.DWORD, 1),
        ("fOutxDsrFlow", wintypes.DWORD, 1),
        ("fDtrControl", wintypes.DWORD, 2),
        ("fDsrSensitivity", wintypes.DWORD, 1),
        ("fTXContinueOnXoff", wintypes.DWORD, 1),
        ("fOutX", wintypes.DWORD, 1),
        ("fInX", wintypes.DWORD, 1),
        ("fErrorChar", wintypes.DWORD, 1),
        ("fNull", wintypes.DWORD, 1),
        ("fRtsControl", wintypes.DWORD, 2),
        ("fAbortOnError", wintypes.DWORD, 1),
        ("fDummy2", wintypes.DWORD, 17),
        ("wReserved", wintypes.WORD),
        ("XonLim", wintypes.WORD),
        ("XoffLim", wintypes.WORD),
        ("ByteSize", wintypes.BYTE),
        ("Parity", wintypes.BYTE),
        ("StopBits", wintypes.BYTE),
        ("XonChar", ctypes.c_char),
        ("XoffChar", ctypes.c_char),
        ("ErrorChar", ctypes.c_char),
        ("EofChar", ctypes.c_char),
        ("EvtChar", ctypes.c_char),
        ("wReserved1", wintypes.WORD),
    ]


class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [
        ("ReadIntervalTimeout", wintypes.DWORD),
        ("ReadTotalTimeoutMultiplier", wintypes.DWORD),
        ("ReadTotalTimeoutConstant", wintypes.DWORD),
        ("WriteTotalTimeoutMultiplier", wintypes.DWORD),
        ("WriteTotalTimeoutConstant", wintypes.DWORD),
    ]


class WinSerial:
    def __init__(self, port="COM12", baud=115200):
        k32 = ctypes.windll.kernel32
        self.k32 = k32
        GENERIC_READ = 0x80000000
        GENERIC_WRITE = 0x40000000
        OPEN_EXISTING = 3
        self.h = k32.CreateFileW(f"\\\\.\\{port}", GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING, 0, None)
        if self.h in (0, -1, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF):
            raise OSError(f"Cannot open {port}, err={k32.GetLastError()}")
        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        if not k32.GetCommState(self.h, ctypes.byref(dcb)):
            raise OSError("GetCommState failed")
        dcb.BaudRate = baud
        dcb.ByteSize = 8
        dcb.Parity = 0
        dcb.StopBits = 0
        dcb.fBinary = 1
        dcb.fParity = 0
        dcb.fOutxCtsFlow = 0
        dcb.fOutxDsrFlow = 0
        dcb.fOutX = 0
        dcb.fInX = 0
        if not k32.SetCommState(self.h, ctypes.byref(dcb)):
            raise OSError("SetCommState failed")
        to = COMMTIMEOUTS(10, 0, 20, 0, 50)
        k32.SetCommTimeouts(self.h, ctypes.byref(to))
        k32.PurgeComm(self.h, 0x000F)

    def read_some(self, n=64):
        buf = ctypes.create_string_buffer(n)
        got = wintypes.DWORD(0)
        ok = self.k32.ReadFile(self.h, buf, n, ctypes.byref(got), None)
        if not ok:
            return b""
        return buf.raw[: got.value]

    def close(self):
        if self.h:
            self.k32.CloseHandle(self.h)
            self.h = None


TCL = r"""
adapter speed 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
target create riscv.cpu riscv -chain-position riscv.cpu
riscv set_mem_access sysbus
init
halt

proc rd {addr} {
    set out [capture [format "mdw 0x%08X" $addr]]
    if {![regexp -nocase {0x[0-9a-f]+:\s+([0-9a-f]+)} $out -> v]} { error "read invalid $out" }
    scan $v %x val
    return [expr {$val & 0xffffffff}]
}
proc wr {addr val} { mww [format "0x%08X" $addr] [format "0x%08X" $val] }
proc setcheck {addr val} {
    wr $addr $val
    set got [rd $addr]
    if {$got != $val} { error [format "setcheck mismatch %08X wrote=%08X got=%08X" $addr $val $got] }
}
proc snapshot {tag} {
    echo [format "SNAP_%s prime=0x%08X" $tag [rd 0x4002102C]]
    foreach a {0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
        echo [format "SNAP_%s %08X=%08X" $tag $a [rd $a]]
    }
}

snapshot PRE
foreach a {0x4002101C 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
    if {[rd $a] != 0} { error "baseline mismatch" }
}
if {[rd 0x40021024] != 1} { error "40021024 != 1" }

proc send_burst {tag bd} {
    setcheck 0x40003C08 0
    setcheck 0x40003C10 $bd
    wr 0x40003C0C 0xF
    setcheck 0x40003C08 1
    echo [format "TX_BEGIN tag=%s bd=%d" $tag $bd]
    # Send 1 prime byte + 4 payload bytes (0x55, 0xAA, 'O', 'K')
    foreach b {0x55 0x55 0xAA 0x4F 0x4B} {
        wr 0x40003C00 $b
        after 5
    }
    after 25
    echo [format "TX_END tag=%s bd=%d" $tag $bd]
    setcheck 0x40003C08 0
}

set saved 0
set rc [catch {
    wr 0x40021800 0
    # Enable GPIO (bit 0) + UART0 (bit 8)
    wr 0x4002180C 0x101
    setcheck 0x4002180C 0x101
    after 5

    # Save GPIOC regs
    foreach a {0x40000204 0x4000025C 0x40000264 0x40000268} {
        set g_orig($a) [rd $a]
        echo [format "GPIOC_ORIG %08X=%08X" $a $g_orig($a)]
    }
    set saved 1

    # Configure GPIOC2 (Pad14) = UART0_TX AF4 (exact SDK uart.c sequence)
    set dir [expr {($g_orig(0x40000204) | 0x4) & ~0x8}]
    set pupd [expr {$g_orig(0x4000025C) & ~((1<<2)|(1<<8)|(1<<3)|(1<<9))}]
    set dr [expr {$g_orig(0x40000264) | 0x4}]
    set afr1 [expr {($g_orig(0x40000268) & ~0xFFF) | (4 << 6) | (4 << 9)}]
    setcheck 0x40000204 $dir
    setcheck 0x4000025C $pupd
    setcheck 0x40000264 $dr
    setcheck 0x40000268 $afr1
    after 10

    # 1. Baseline CP=0, T16=0 (~6.50 MHz -> expect BAUD ~ 56 at 115200)
    for {set bd 48} {$bd <= 65} {incr bd} {
        send_burst BASE_CP0 $bd
    }

    # 2. Primary Candidate CP=30 (0x1E), T16=2, FINE=0 (reg24=0x5 -> expect BAUD ~ 138 at 115200)
    setcheck 0x4002101C 30
    setcheck 0x40021024 0x00000005
    after 15
    for {set bd 128} {$bd <= 150} {incr bd} {
        send_burst CAND_T2 $bd
    }

    # 3. Fine Candidate CP=30 (0x1E), T16=3, FINE=28 (reg24=0x38007 -> expect BAUD ~ 139 at 115200)
    setcheck 0x40021024 0x00038007
    after 15
    for {set bd 128} {$bd <= 150} {incr bd} {
        send_burst CAND_T3F28 $bd
    }
} msg]

echo "RUN_CODE=$rc MSG=$msg"
wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
after 10
wr 0x40003C08 0
wr 0x40003C10 0
wr 0x40003C0C 0xF
if {$saved} {
    foreach a {0x40000268 0x40000264 0x4000025C 0x40000204} {
        wr $a $g_orig($a)
        echo [format "GPIOC_RESTORED %08X=%08X exp=%08X" $a [rd $a] $g_orig($a)]
    }
}
wr 0x4002180C 0
snapshot POST
shutdown
""".strip() + "\n"


def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    cfg = OUT_DIR / f"stage2d_com12_crystal_{ts}.tcl"
    log_p = OUT_DIR / f"stage2d_com12_crystal_{ts}.log"
    cfg.write_text(TCL, encoding="utf-8")

    ser = WinSerial("COM12", 115200)
    rx_lock = threading.Lock()
    cur_bucket = {"key": None, "data": bytearray()}
    buckets = {}
    stop_flag = threading.Event()

    def rx_worker():
        while not stop_flag.is_set():
            chunk = ser.read_some(64)
            if chunk:
                with rx_lock:
                    if cur_bucket["key"] is not None:
                        cur_bucket["data"].extend(chunk)

    th = threading.Thread(target=rx_worker, daemon=True)
    th.start()

    proc = subprocess.Popen(
        [str(OPENOCD), "-f", cfg.as_posix()],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1
    )
    lines = []
    for line in proc.stdout:
        line = line.rstrip("\r\n")
        lines.append(line)
        if any(line.startswith(k) for k in ("SNAP_", "GPIOC_", "RUN_CODE=")):
            print(line)
        m1 = re.match(r"TX_BEGIN tag=(\S+) bd=(\d+)", line)
        if m1:
            with rx_lock:
                cur_bucket["key"] = (m1.group(1), int(m1.group(2)))
                cur_bucket["data"] = bytearray()
        m2 = re.match(r"TX_END tag=(\S+) bd=(\d+)", line)
        if m2:
            time.sleep(0.02)
            with rx_lock:
                k = (m2.group(1), int(m2.group(2)))
                buckets[k] = bytes(cur_bucket["data"])
                cur_bucket["key"] = None
    proc.wait(timeout=30)
    stop_flag.set()
    th.join(timeout=2)
    ser.close()

    log_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"rc={proc.returncode} log={log_p}")

    # Analyze passbands where payload b"\x55\xAAOK" appears cleanly!
    summary = {}
    for tag in ("BASE_CP0", "CAND_T2", "CAND_T3F28"):
        pass_bds = []
        detail = []
        for (t, bd), raw in sorted(buckets.items()):
            if t != tag:
                continue
            ok = (b"\x55\xaaOK" in raw)
            if ok:
                pass_bds.append(bd)
            detail.append({"bd": bd, "rx_hex": raw.hex(), "ok": ok})
        if pass_bds:
            mid_bd = 0.5 * (min(pass_bds) + max(pass_bds))
            f_mhz = mid_bd * 115200.0 / 1e6
            half_span_mhz = 0.5 * (max(pass_bds) - min(pass_bds)) * 115200.0 / 1e6
        else:
            mid_bd = f_mhz = half_span_mhz = None
        summary[tag] = {
            "pass_bds": pass_bds,
            "min_bd": min(pass_bds) if pass_bds else None,
            "max_bd": max(pass_bds) if pass_bds else None,
            "mid_bd": mid_bd,
            "crystal_fpclk_mhz": round(f_mhz, 4) if f_mhz else None,
            "passband_half_span_mhz": round(half_span_mhz, 4) if half_span_mhz is not None else None,
            "err_vs_16m_pct": round((f_mhz - 16.0) / 16.0 * 100.0, 3) if f_mhz else None,
            "detail": detail,
        }
        print(f"  {tag:10s}: pass_bds={pass_bds} -> mid_bd={mid_bd} => Crystal FPCLK = {summary[tag]['crystal_fpclk_mhz']} MHz (err vs 16M: {summary[tag]['err_vs_16m_pct']}%)")

    (OUT_DIR / f"stage2d_com12_crystal_{ts}.json").write_text(json.dumps({"ts": ts, "summary": summary}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
