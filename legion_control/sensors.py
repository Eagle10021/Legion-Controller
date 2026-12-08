"""
Live readings for the Home page, like Legion Toolkit's sensors: CPU and GPU use, clocks, temperatures and fans.
Temperatures and fans come from the embedded controller (legion_laptop's hwmon) when that module is loaded, so
reading them never wakes the NVIDIA GPU; nvidia-smi is only asked while the GPU is already awake.
"""
import glob
import json
import os
import re
import subprocess

from . import devices
from . import settings as cfg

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


# ------------------------------------------------------------------ short chip names for the card headers
def cpu_name():
    """'AMD Ryzen 7 5800H with Radeon Graphics' -> 'Ryzen 7 5800H'; Intel names lose (R), (TM) and 'CPU @ ...'."""
    for line in (_read("/proc/cpuinfo", "") or "").splitlines():
        if line.startswith("model name"):
            name = line.split(":", 1)[1]
            name = re.sub(r"\((R|TM|tm)\)", "", name)
            name = re.sub(r"\s+with\s+Radeon.*$|\s+\d+-Core Processor.*$|\s+CPU\s+@.*$|\s+Processor$", "", name)
            name = re.sub(r"^(AMD|Intel)\s+|^\d+th Gen\s+", "", name.strip())
            return re.sub(r"\s+", " ", name).strip() or None
    return None


def short_gpu_name(name):
    """'NVIDIA GeForce RTX 3060 Laptop GPU' or the lspci 'GeForce RTX 3060 Mobile / Max-Q' -> 'RTX 3060M'."""
    name = re.sub(r"^(NVIDIA\s+)?(GeForce\s+)?", "", name.strip())
    name = re.sub(r"\s*/\s*Max-Q.*$", "", name)
    return re.sub(r"\s+(Laptop GPU|Mobile)$", "M", name).strip()


def _lspci_gpu():
    try:
        out = subprocess.run(["lspci", "-d", "10de::0300"], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"\[(GeForce[^\]]*)\]", out)
    return short_gpu_name(m.group(1)) if m else None


class Sensors:
    # The NVIDIA name and its maximum power limit need nvidia-smi, which is only run while the GPU is awake;
    # they are kept here so the card can show them while it sleeps.
    GPU_INFO = os.path.join(cfg.CONFIG_DIR, "gpu-info.json")

    def __init__(self):
        self._cpu_prev = None
        self._legion = _hwmon("legion_hwmon")
        self._k10 = _hwmon("k10temp")
        self._amdgpu = _hwmon("amdgpu")
        self._cpu_name = cpu_name()
        try:
            with open(self.GPU_INFO) as f:
                self._gpu_info = json.load(f)
        except (OSError, ValueError):
            self._gpu_info = {}
        if not self._gpu_info.get("name"):
            self._gpu_info["name"] = _lspci_gpu()

    def _remember_gpu(self, name, max_power):
        info = {"name": short_gpu_name(name), "max_power": max_power}
        if info == self._gpu_info:
            return
        self._gpu_info = info
        try:
            with open(self.GPU_INFO, "w") as f:
                json.dump(info, f)
        except OSError:
            pass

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

    def _apu(self):
        """AMD APUs: the whole chip's power (amdgpu PPT), the integrated GPU's clock and use. None when absent."""
        base = self._amdgpu
        if not base or (_read(f"{base}/power1_label", "") or "").strip() != "PPT":
            return None
        def num(path):
            v = _read(path)
            return int(v) if v and v.isdigit() else None
        power = num(f"{base}/power1_input") or num(f"{base}/power1_average")
        clock = num(f"{base}/freq1_input")
        return {"power": round(power / 1e6, 1) if power is not None else None,
                "igpu_clock": round(clock / 1e6) if clock is not None else None,
                "igpu_use": num(f"{base}/device/gpu_busy_percent")}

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
        apu = self._apu()
        out = {"cpu": {"use": self._cpu_use(), "clock": self._cpu_clock(), "temp": cpu_temp,
                       "fan": fans[0] if fans else None, "apu": apu is not None,
                       "power": apu and apu["power"], "igpu_clock": apu and apu["igpu_clock"],
                       "igpu_use": apu and apu["igpu_use"], "name": self._cpu_name},
               "gpu": {"state": devices.dgpu_state(), "use": None, "clock": None, "memclock": None,
                       "temp": self._temp("gpu"), "power": None, "fan": fans[1] if len(fans) > 1 else None,
                       "name": self._gpu_info.get("name"), "max_power": self._gpu_info.get("max_power")},
               "fan_scale": FAN_SCALE}
        if out["gpu"]["state"] == "active":
            try:
                line = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,clocks.gr,clocks.mem,temperature.gpu,"
                                       "power.draw,name,power.max_limit", "--format=csv,noheader,nounits"], capture_output=True,
                                      text=True, timeout=3).stdout.strip().splitlines()[0]
                use, clock, mem, temp, power, name, max_power = (v.strip() for v in line.split(","))
                try:
                    self._remember_gpu(name, round(float(max_power)))
                except ValueError:
                    self._remember_gpu(name, None)
                out["gpu"]["name"], out["gpu"]["max_power"] = self._gpu_info["name"], self._gpu_info["max_power"]
                g = out["gpu"]
                g["use"], g["clock"], g["memclock"] = int(float(use)), int(float(clock)), int(float(mem))
                g["temp"] = g["temp"] if g["temp"] is not None else int(float(temp))
                g["power"] = round(float(power), 1)
            except (OSError, IndexError, ValueError, subprocess.TimeoutExpired):
                pass
        return out
