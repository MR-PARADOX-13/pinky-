import platform
import socket

import psutil


class SystemTool:

    def status(self):

        battery = (
            psutil.sensors_battery()
        )

        battery_text = "unknown"

        if battery:

            battery_text = (
                f"{battery.percent:.0f}%"
            )

            if battery.power_plugged:
                battery_text += (
                    " and charging"
                )

        memory = (
            psutil.virtual_memory()
        )

        disk = (
            psutil.disk_usage("/")
        )

        return {
            "os":
                platform.platform(),

            "hostname":
                socket.gethostname(),

            "cpu_percent":
                psutil.cpu_percent(
                    interval=0.5
                ),

            "ram_percent":
                memory.percent,

            "ram_available_gb":
                round(
                    memory.available
                    / 1024**3,
                    2,
                ),

            "disk_percent":
                disk.percent,

            "disk_free_gb":
                round(
                    disk.free
                    / 1024**3,
                    2,
                ),

            "battery":
                battery_text,
        }

    def formatted_status(self):

        data = self.status()

        return (
            f"Operating system: "
            f"{data['os']}\n"

            f"Hostname: "
            f"{data['hostname']}\n"

            f"CPU usage: "
            f"{data['cpu_percent']} percent\n"

            f"RAM usage: "
            f"{data['ram_percent']} percent\n"

            f"RAM available: "
            f"{data['ram_available_gb']} GB\n"

            f"Disk usage: "
            f"{data['disk_percent']} percent\n"

            f"Disk free: "
            f"{data['disk_free_gb']} GB\n"

            f"Battery: "
            f"{data['battery']}"
        )
