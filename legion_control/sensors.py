"""
Live readings for the Home page, like Legion Toolkit's sensors: CPU and GPU use, clocks, temperatures and fans.
Temperatures and fans come from the embedded controller (legion_laptop's hwmon) when that module is loaded, so
reading them never wakes the NVIDIA GPU; nvidia-smi is only asked while the GPU is already awake.
"""
import glob
import os
import subprocess

from . import devices

FAN_SCALE = 5500   # rpm shown as a full bar (the EC reports a meaningless maximum)


def _read(path, default=None):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def _hwmon(name):
    for path in glob.glob("/sys/class/hwmon/hwmon*"):
        if _read(os.path.join(path, "name")) == name:
            return path
    return None


class Sensors:
    def __init__(self):
        self._cpu_prev = None
        self._legion = _hwmon("legion_hwmon")
        self._k10 = _hwmon("k10temp")
        self._amdgpu = _hwmon("amdgpu")

    def _cpu_use(self):
        line = _read("/proc/stat", "").splitlines()[:1]
        if not line:
            return None
        values = [int(v) for v in line[0].split()[1:]]
        idle, total = values[3] + values[4], sum(values)
        prev, self._cpu_prev = self._cpu_prev, (idle, total)
        if not prev or total == prev[1]:
            return None
        return round(100 * (1 - (idle - prev[0]) / (total - prev[1])))

    @staticmethod
    def _cpu_clock():
        freqs = [int(v) for v in (_read(p) for p in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq"))
                 if v and v.isdigit()]
        return round(sum(freqs) / len(freqs) / 1000) if freqs else None

    def _temp(self, index_label):
        if self._legion:
            for i in (1, 2, 3):
                if index_label.lower() in (_read(f"{self._legion}/temp{i}_label", "") or "").lower():
                    value = _read(f"{self._legion}/temp{i}_input")
                    return round(int(value) / 1000) if value and value.lstrip("-").isdigit() else None
        return None

    def _fans(self):
        fans = []
        for base in (self._legion, _hwmon("yogafan")):
            if not base:
                continue
            for i in (1, 2):
                value = _read(f"{base}/fan{i}_input")
                if value and value.isdigit():
                    fans.append(int(value))
            if fans:
                break
        return fans

    def sample(self):
        cpu_temp = self._temp("cpu")
        if cpu_temp is None and self._k10:
            value = _read(f"{self._k10}/temp1_input")
            cpu_temp = round(int(value) / 1000) if value and value.isdigit() else None
        fans = self._fans()
        out = {"cpu": {"use": self._cpu_use(), "clock": self._cpu_clock(), "temp": cpu_temp,
                       "fan": fans[0] if fans else None},
               "gpu": {"state": devices.dgpu_state(), "use": None, "clock": None, "memclock": None,
                       "temp": self._temp("gpu"), "power": None, "fan": fans[1] if len(fans) > 1 else None},
               "fan_scale": FAN_SCALE}
        if out["gpu"]["state"] == "active":
            try:
                line = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,clocks.gr,clocks.mem,temperature.gpu,"
                                       "power.draw", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                                      timeout=3).stdout.strip().splitlines()[0]
                use, clock, mem, temp, power = (v.strip() for v in line.split(","))
                g = out["gpu"]
                g["use"], g["clock"], g["memclock"] = int(float(use)), int(float(clock)), int(float(mem))
                g["temp"] = g["temp"] if g["temp"] is not None else int(float(temp))
                g["power"] = round(float(power), 1)
            except (OSError, IndexError, ValueError, subprocess.TimeoutExpired):
                pass
        return out
