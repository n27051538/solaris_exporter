#!/usr/bin/python
"""
solaris_exporter.py
See version in solaris_exporter_build_info metric or exporter_version var below
    2020 Jan 31. Initial
    2020 Feb 04. Added UpTime in UpTimeCollector.
    2020 Feb 09. Added DiskErrorCollector, ZpoolCollector, FmadmCollector, SVCSCollector, FCinfoCollector
    2020 Dec 17. Added PrtdiagCollector, MetaStatCollector, MetaDBCollector
    2021 Jan 05. Added TextFileCollector, SVCSCollector now enabled for all zones (Thanks to Marcel Peter)
    2021 Mar 01. Fixed psutil version to 5.7.0 (something changed in the newer versions, have to time to look at)
    2022 Jan 24. Added support for Python 3.7.
    2022 Feb 04. Documentation update for support of Solaris 11.4.41.
    2022 Feb 05. Fixed support of Python 2.7 for Solaris 11.4.41 (https://github.com/n27051538/solaris_exporter/issues/7).
    2022 May 04. Added LdomsLsCollector (https://github.com/n27051538/solaris_exporter/discussions/11) .
    2025 Jan 16. Added InventoryCPUCollector, InventoryMemCollector, InventoryOSinfoCollector
                  - all for inventory requests in prometheus
    2026 Dec 16. Added two-way SSL (mutual TLS / mTLS) support for secure metrics scraping.
                 MisSpellFix - Fixes the typo in the CpuTimeCollector statistic label ('oiwait' -> 'iowait') and removes
                               trailing spaces in the CpuLoadCollector 'load5m' label.
                 CompFix - Wraps multiple exception types in parentheses (except (IndexError, ValueError):) in DiskSpaceCollector
                           and InventoryMemCollector so the file parses under Python 3.3 and 3.7 as well as Python 2.7;
                         - defines the missing inventory_mem_collector_timeouts and inventory_mem_collector_errors counters
                           in InventoryMemCollector;
                         - changes line.split(" ") to line.split() when parsing prctl and prtconf output;
                         - prevents UnboundLocalError in NetworkCollector, PerZoneCpuCollector, FCinfoCollector, and
                           get_disk_dictionary() on missing fields or error states;
                         - guards against IndexError in get_disk_dictionary() and InventoryOSinfoCollector;
                         - restricts MetaDBCollector fault flag checks ('W', 'D', 'M') to the flags column before '/dev/';
                         - fixes missing parentheses on text_object.close() calls.
                 SslFix  - Adds optional mutual TLS (mTLS) support across Python 2.7, 3.3, and 3.7 without upgrading prometheus_client by extending
                           _ThreadingSimpleServer and MetricsHandler.factory(registry), deferring do_handshake() to the worker thread inside setup(),
                           enabling allow_reuse_address = True, logging actual exception details in my_http_error_handler, reading optional
                           certificate paths from SOLARIS_EXPORTER_SSL_CERT, SOLARIS_EXPORTER_SSL_KEY, and SOLARIS_EXPORTER_SSL_CA
                           (keeping plain HTTP active when unset, and raising ValueError on partial SSL configuration).
    2026 Dec 18. Reliability, caching, and runtime configuration improvements.
                 RelFix  - Prevents UnboundLocalError on errors/timeouts in SVCSCollector (early return) and on unexpected kstat keys
                           in PerZoneCapsCollector;
                         - adds parse_kstat_line() helper to prevent IndexError across all kstat collectors and get_pset_dictionary();
                         - switches LdomsLsCollector to key=value dictionary parsing with flag padding and ValueError protection;
                         - fixes FNULL file descriptor leak on OSError, prevents UnicodeDecodeError via errors='replace', and uses
                           threading.Event for accurate timeout detection in run_shell_command();
                         - replaces scrape-counter caching in PrtdiagCollector with thread-safe 600s TTL caching, caches heavy
                           prtconf output in InventoryMemCollector for 600s, and prevents overwriting cached dictionaries with empty dicts;
                         - registers FCinfoCollector, FmadmCollector, PrtdiagCollector, MetaDBCollector, and MetaStatCollector
                           only when their binaries exist and are executable on the system;
                         - validates existence and read permissions of mTLS certificate, key, and CA files before binding socket;
                         - adds SOLARIS_EXPORTER_PORT, SOLARIS_EXPORTER_ADDR, and SOLARIS_EXPORTER_TEXTFILE_PATH env vars
                           and graceful shutdown on SIGTERM/SIGINT.
                         - TextFileCollector will warn if wrong metrics are detected
                         - PrtdiagCollector RC will not be 0 if TimeOuted
                         - BuildInfoCollector


Written by Alexander Golikov for collecting SPARC Solaris metrics for Prometheus.

Tested on Solaris 11.3.25, 11.4.4, 11.4.41, 10u11(limited) SPARC.
Also work on x86 platform, community-tested with Openindiana (x86) (OI-hipster-minimal-20201031.iso)

This exporter provides:
  - Solaris Zones CPU Usage with processor sets info (PerZoneCpuCollector);
  - Solaris Zones Virtual Memory (SWAP) Resource Capping (PerZoneCapsCollector);
  - Common CPU stats (CpuTimeCollector);
  - Avg Load (CpuLoadCollector);
  - Disk IO (DiskIOCollector);
  - Disk Errors (DiskErrorCollector);
  - Disk Space (DiskSpaceCollector, requires 'file_dac_search' priv for solaris zones)
  - Memory Usage, swap-in, swap-out (MemCollector);
  - Network Interfaces (NetworkCollector);
  - Node time, uptime (CurTimeCollector, UpTimeCollector);
  - FC links Multipath (FCinfoCollector, /usr/sbin/mpathadm list lu)
  - System Services health via 'svcs -x' command (SVCSCollector);
  - Whole system health via 'fmadm faulty' (FmadmCollector), requires pfexec of '/usr/sbin/fmadm'.
  - Zpool devices health via 'zpool status' command (ZpoolCollector)
  - Solaris Volume Manager disk status (MetaStatCollector, MetaDBCollector).
  - Get info from text files *.prom in folder provided by text_file_path var (TextFileCollector).
  - Inventory infirmation (InventoryCPUCollector, InventoryMemCollector, InventoryOSinfoCollector, DiskSpaceCollector, BuildInfoCollector)
  - Optional mutual TLS (mTLS / two-way SSL) authentication for Prometheus scraping (via SOLARIS_EXPORTER_SSL_* env vars).
  - Configuration via environment variables SOLARIS_EXPORTER_ADDR, SOLARIS_EXPORTER_PORT, SOLARIS_EXPORTER_TEXTFILE_PATH


Installation. To use this exporter you need python2.7 or python3.x and its modules prometheus_client, psutil.


    Solaris 10u11:
        # Setup proxy vars to have access to internet
            export http_proxy=http://proxy.example.com:3128
            export https_proxy=http://proxy.example.com:3128
        # Install pkgutil
            wget http://get.opencsw.org/now
            pkgadd -d ./now
        # Update repo list
            /opt/csw/bin/pkgutil -U
        # Install Python 2.7 or Python 3.3 (it works on both)
            # Python 2.7 (preferred)
                /opt/csw/bin/pkgutil -y -i python27
                /opt/csw/bin/pkgutil -y -i python27_dev
                /opt/csw/bin/pkgutil -y -i py_pip
                /usr/sbin/pkgchk -L CSWpy-pip               # list installed files if you need
            # or Python 3.3
                /opt/csw/bin/pkgutil -y -i python33
                /opt/csw/bin/pkgutil -y -i python33_dev
                # pip3 is not included in pkgutil, we need to install it by hands
                # download pip3.3 installer [https://bootstrap.pypa.io/pip/3.3/get-pip.py] and run it with python3.3
                /opt/csw/bin/python3.3 get-pip.py
        #Install gcc5core
            /opt/csw/bin/pkgutil -y -i gcc5core
        # Install Python module prometheus_client==0.7.1
            # Python 2.7
                /opt/csw/bin/pip2.7 install prometheus_client
            # or Python 3.3
                /opt/csw/bin/pip3.3 install prometheus_client
        # Install Python module psutil, it have to compile some libs, but we preinstalled all that needed
            ln -s /opt/csw/bin/gcc-5.5 /opt/csw/bin/gcc-5.2
            # Python 2.7
                # note that the latest version of psutil not supports Python2.7,
                # that is why version of psutil is fixed to '5.7.0'
                    /opt/csw/bin/pip2.7 install psutil==5.7.0
            # or Python 3.3
                /opt/csw/bin/pip3.3 install psutil
        # Run exporter, check http://ip:9100
            # Python 2.7
            export LANG=C
            /opt/csw/bin/python2.7 solaris_exporter.py
            # or Python 3.3
            export LANG=C
            /opt/csw/bin/python3.3 solaris_exporter.py


    Solaris 11.4.4(this way works with Python 2.7, it is included in this release):
        # Setup proxy vars to have access to internet
            export http_proxy=http://proxy.example.com:3128
            export https_proxy=http://proxy.example.com:3128
        # Install Python 2.7 module prometheus_client
            pip-2.7 install prometheus_client==0.7.1
        # Install Python 2.7 module psutil, it have to compile some libs
        # Also you could get psutil for Python 2.7 via 'pkg install library/python/psutil-27',
        # but it returns wrong Network statistics, tested from Solaris 11.4.4 repo.
        # The latest version of psutil not supports Python2.7, that is why version of psutil is fixed on '5.7.0'
            pkg install pkg:/developer/gcc/gcc-c-5
            ln -s /usr/bin/gcc /usr/bin/cc
            export CFLAGS=-m32
            pip-2.7 install psutil==5.7.0
            # if you have troubles with compilation, try to switch to gcc-c-9 and Python 3.7
        # Run exporter, check http://ip:9100
            export LANG=C
            python2.7 solaris_exporter.py


    Solaris 11.4.41(this way works with Python 3.7):
        # Setup proxy vars to have access to internet
            export http_proxy=http://proxy.example.com:3128
            export https_proxy=http://proxy.example.com:3128
        # Install Python 3.7 module prometheus_client
            pip-3.7 install prometheus_client==0.7.1
        # Install Python 3.7 module psutil
        # Also you could get psutil for Python 3.7 via 'pkg install library/python/psutil-37',
        # but its old version '5.6.7' not adapted for Sol11.4.41 changes, fails at 'swap -l' output, have network dev inaccuracy.
        # The best way is to install actual version of psutil (tested on '5.9.0')
            pkg install pkg:/developer/gcc/gcc-c-9
            ln -s /usr/bin/gcc /usr/bin/cc
            pip-3.7 install psutil==5.9.0
        # Run exporter, check http://ip:9100
            export LANG=C
            python3.7 solaris_exporter.py

"""
import time
import re
import subprocess
import threading
import socket
#SslFix Import ssl and sys for Python 2.7/3.3/3.7 mTLS support and error logging
import signal
import ssl
import sys
import psutil
from psutil import _psutil_sunos as cext
import os
from prometheus_client.core import REGISTRY, Counter, Gauge, GaugeMetricFamily, CounterMetricFamily, UntypedMetricFamily
from prometheus_client.parser import text_string_to_metric_families
from prometheus_client import start_http_server
from glob import glob
from collections import namedtuple

exporter_version = 'v2026Dec18'
exporter_port = int(os.environ.get('SOLARIS_EXPORTER_PORT', 9100))
exporter_addr = os.environ.get('SOLARIS_EXPORTER_ADDR', '0.0.0.0')
text_file_path = os.environ.get('SOLARIS_EXPORTER_TEXTFILE_PATH', '/opt/solaris_exporter/')
#SslFix Optional mTLS certificate paths (also configurable via env vars); leave empty for plain HTTP
ssl_certfile = os.environ.get('SOLARIS_EXPORTER_SSL_CERT', '')
ssl_keyfile = os.environ.get('SOLARIS_EXPORTER_SSL_KEY', '')
ssl_cafile = os.environ.get('SOLARIS_EXPORTER_SSL_CA', '')

dictionaries_refresh_interval_sec = 600
disk_operations_dictionary = {
    'reads': 'number of read operations',
    'writes': 'number of write operations',
    'nread': 'number of bytes read',
    'nwritten': 'number of bytes written',

    'wlentime': 'cumulative wait length time product',
    'rlentime': 'cumulative run length time product',

    'rtime': 'cumulative run service time',
    'wtime': 'cumulative wait pre-service time',

    'rcnt': 'count of elements in run state',
    'wcnt': 'count of elements in wait state',

    'crtime': 'creation time in seconds with nano',
    'snaptime': 'time of last data snapshot in seconds with nano',

    'rlastupdate': 'last time run queue changed in seconds with nano',
    'wlastupdate': 'last time wait queue changed in seconds with nano',
}
per_zone_cpu_counters_dictionary = {
    'cpu_nsec_kernel': 'per CPU microstate counter kernel time for zone, seconds',
    'cpu_nsec_user': 'per CPU microstate counter user time for zone, seconds',
    'readch': 'bytes read for zone',
    'writech': 'bytes wrote for zone',
    'sysread': 'read count for zone',
    'syswrite': 'write count for zone',
    'syscall': 'system calls for zone',
    'sysexec': 'execs for zone',
    'sysfork': 'forks for zone',
    'sysspawn': 'spawns for zone',
}


def run_shell_command(commandline, timeout):
    """
    Run OS command with timeout and status return. Also works in Python 2.7.
    Example:
    output, task_return_code, task_timeouted = run_shell_command('shell command text', timeout)
    """
    output = b""
    task_timeouted = False
    task_return_code = 100
    FNULL = open(os.devnull, 'w')
    try:
        try:
            task = subprocess.Popen(commandline.split(), shell=False, stdout=subprocess.PIPE, stderr=FNULL)
        except OSError:
            task_return_code = 101
            return "", task_return_code, task_timeouted

        task_stop_time = time.time() + timeout
        # Use an event to accurately track whether the killer thread terminated the process
        timeout_event = threading.Event()

        def killer_for_task(task, task_stop_time, timeout_event):
            while task.poll() is None and time.time() < task_stop_time:
                time.sleep(0.1)
            if task.poll() is None and time.time() >= task_stop_time:
                timeout_event.set()
                try:
                    task.kill()
                    try:
                        task.stdout.close()
                    except (ValueError, IOError):
                        pass
                except OSError:
                    pass

        killer_job = threading.Thread(target=killer_for_task, args=(task, task_stop_time, timeout_event))
        killer_job.start()

        # Wait for subprocess complete. Timeout is controlled by thread killer_job
        try:
            output = task.communicate()[0] or b""
        except ValueError:
            pass

        killer_job.join()

        if timeout_event.is_set():
            task_timeouted = True
        else:
            task_return_code = task.returncode

        try:
            task.stdout.close()
        except ValueError:
            pass
    finally:
        # Always close FNULL even if subprocess.Popen raises OSError
        FNULL.close()

    # Decode with errors='replace' to prevent UnicodeDecodeError on non-UTF-8 hardware/firmware strings
    if not isinstance(output, str):
        output = output.decode('utf-8', errors='replace')
    return output, task_return_code, task_timeouted


def parse_kstat_line(line):
    """
    Safely parse a single 'kstat -p' output line into (kstatkey_list, value).
    Returns (None, None) if the line is empty or malformed.
    """
    if not line:
        return None, None
    kstatkeyvalue = line.split("\t")
    if len(kstatkeyvalue) < 2:
        return None, None
    kstatkeyvalue[0] = re.sub('[ ,!=]', '_', kstatkeyvalue[0]).replace(",", ".")
    kstatkey = kstatkeyvalue[0].split(":")
    if len(kstatkey) < 4:
        return None, None
    return kstatkey, kstatkeyvalue[1]


def get_disk_dictionary():
    """
    function returns dict in format:
    {kernel_disk_name: [admin_disk_name, disk_description, disk_size]}

    emulates this commands:
    # /usr/bin/iostat -E | grep Soft | awk '{ print $1}' > /tmp/a;
    # /usr/bin/iostat -En | grep Soft|awk '{ print $1 }' > /tmp/b; paste /tmp/a /tmp/b
    # /usr/bin/rm /tmp/a /tmp/b
    """

    disk_dictionary = {}
    iostatE, iostatE_return_code, iostatE_timeouted = run_shell_command('/usr/bin/iostat -E', 4)
    iostatEn, iostatEn_return_code, iostatEn_timeouted = run_shell_command('/usr/bin/iostat -En', 4)

    if iostatE_timeouted is False and iostatE_return_code == 0 and iostatEn_timeouted is False and iostatEn_return_code == 0:
        iostatE_lines = iostatE.splitlines()
        kernel_disk_name = []
        for iostatE_line in iostatE_lines:
            if "Soft" in iostatE_line:
                diskstrings = iostatE_line.split()
                kernel_disk_name.append(diskstrings[0])

        iostatEn_lines = iostatEn.splitlines()
        admin_disk_name = []
        disk_size = []
        j = 0
        for iostatEn_line in iostatEn_lines:
            if "Soft" in iostatEn_line:
                diskstrings = iostatEn_line.split()
                admin_disk_name.append(diskstrings[0])
                # init default one_disk_desc
                one_disk_desc = "virtual/unknown"  
            elif "Vendor" in iostatEn_line:
                one_disk_desc = re.sub(r'Vendor: (.*[^ ]) *Product: (.*[^ ]) *(Revision|Size).*', r'\1 \2',
                                       iostatEn_line)
                one_disk_desc = re.sub(r' +', ' ', one_disk_desc)  # replace double spaces by one space
            elif "Size" in iostatEn_line:
                size = re.sub(r'Size: .*<(.*[^ ]) bytes>.*', r'\1', iostatEn_line)
                disk_size.append(size)
                #CompFix Guard against IndexError if iostat -E and iostat -En disk counts differ
                if j < len(kernel_disk_name) and j < len(admin_disk_name):
                    disk_dictionary.update({kernel_disk_name[j]: [admin_disk_name[j], one_disk_desc, disk_size[j]]})                
                j += 1
    return (disk_dictionary)


class NetworkCollector(object):
    """
    Network Interfaces stats
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4
    NetworkCollector_Timeouts = Counter('solaris_exporter_network_usage_timeouts',
                                        'Number of times when collector ran' +
                                        ' more than ' + str(max_time_to_run) + ' seconds')
    NetworkCollector_Errors = Counter('solaris_exporter_network_usage_errors', 'Number of times when collector ran' +
                                      ' with errors')
    network_collector_run_time = Gauge('solaris_exporter_network_usage_processing', 'Time spent processing request')

    def collect_unused(self):
        with self.network_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('kstat -p -c net :::*bytes64',
                                                                         self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                network_usage = CounterMetricFamily("solaris_exporter_network_usage", 'kstat counters',
                                                    labels=['driver', 'name', 'statistic', 'host'])
                for line in lines:
                    kstatkeyvalue = line.split("\t")
                    kstatkeyvalue[0] = re.sub('[ ,!=]', '_', kstatkeyvalue[0]).replace(",", ".")
                    kstatkey = kstatkeyvalue[0].split(":")
                    driver = kstatkey[0]
                    # instance = kstatkey[1]
                    name = kstatkey[2]
                    statistic = kstatkey[3].replace('obytes', 'output-bytes').replace('rbytes', 'input-bytes').replace(
                        'odropbytes', 'output-dropped-bytes').replace('idropbytes', 'input-dropped-bytes')
                    value = kstatkeyvalue[1]
                    if value == "" or name == "class":
                        continue
                    network_usage.add_metric([driver, name, statistic, host_name], value)
            else:
                self.NetworkCollector_Errors.inc()
                if task_timeouted:
                    self.NetworkCollector_Timeouts.inc()
        yield network_usage

    def collect(self):
        with self.network_collector_run_time.time():
            network_usage = CounterMetricFamily("solaris_exporter_network_usage", 'kstat counters',
                                                labels=['NIC', 'statistic', 'host'])
            try:
                net_stats = psutil.net_io_counters(pernic=True)
            except RuntimeError:
                self.NetworkCollector_Errors.inc()
            else:
                for NIC in net_stats:
                    network_usage.add_metric([NIC, 'bytes_sent', host_name], net_stats[NIC].bytes_sent)
                    network_usage.add_metric([NIC, 'bytes_recv', host_name], net_stats[NIC].bytes_recv)
                    network_usage.add_metric([NIC, 'errin', host_name], net_stats[NIC].errin)
                    network_usage.add_metric([NIC, 'errout', host_name], net_stats[NIC].errout)
                    network_usage.add_metric([NIC, 'dropin', host_name], net_stats[NIC].dropin)
                    network_usage.add_metric([NIC, 'dropout', host_name], net_stats[NIC].dropout)
            yield network_usage


class DiskIOCollector(object):
    """
    Disk IO Stats
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4
    disk_io_collector_timeouts = Counter('solaris_exporter_diskio_usage_timeouts',
                                         'Number of times when collector ran' +
                                         ' more than ' + str(max_time_to_run) + ' seconds')
    disk_io_collector_errors = Counter('solaris_exporter_diskio_usage_errors', 'Number of times when collector ran' +
                                       ' with errors')
    disk_io_collector_run_time = Gauge('solaris_exporter_diskio_usage_processing', 'Time spent processing request')

    def collect(self):
        with self.disk_io_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('kstat -p -c disk', self.max_time_to_run)
            disk_io_usage = CounterMetricFamily("solaris_exporter_diskio_usage", 'kstat counters',
                                                labels=['driver', 'name', 'statistic', 'stat_desc',
                                                        'admin_name', 'admin_desc', 'host'])
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                for line in lines:
                    # Validate kstat line format before accessing elements
                    kstatkey, value = parse_kstat_line(line)
                    if kstatkey is None:
                        continue
                    driver = kstatkey[0]
                    # instance = kstatkey[1]
                    name = kstatkey[2]
                    statistic = kstatkey[3]

                    # skip useless values
                    if value == "" or value == "disk":
                        continue
                    # skip useless statistic
                    if statistic in ['wlastupdate', 'rlastupdate', 'rcnt', 'wcnt', 'crtime', 'snaptime']:
                        continue

                    # resolve admin_name and admin_desc via dictionary
                    try:
                        admin_name = disk_dictionary[name][0]
                        admin_desc = disk_dictionary[name][1]
                    except KeyError:
                        admin_name = "unknown"
                        admin_desc = "unknown"

                    # resolve stat_desc via dictionary
                    try:
                        stat_desc = disk_operations_dictionary[statistic]
                    except KeyError:
                        stat_desc = "unknown"

                    disk_io_usage.add_metric([driver, name, statistic, stat_desc, admin_name, admin_desc,
                                              host_name], float(value))
            else:
                self.disk_io_collector_errors.inc()
                if task_timeouted:
                    self.disk_io_collector_timeouts.inc()
            yield disk_io_usage


class DiskErrorCollector(object):
    """
    Disk Error Stats
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4
    disk_er_collector_timeouts = Counter('solaris_exporter_disk_error_collector_timeouts',
                                         'Number of times when collector ran' +
                                         ' more than ' + str(max_time_to_run) + ' seconds')
    disk_er_collector_errors = Counter('solaris_exporter_disk_error_collector_errors',
                                       'Number of times when collector ran' +
                                       ' with errors')
    disk_er_collector_run_time = Gauge('solaris_exporter_disk_errors_collector_processing',
                                       'Time spent processing request')

    def collect(self):
        with self.disk_er_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('kstat -p -c device_error :::/.*Errors/',
                                                                         self.max_time_to_run)
            disk_errors = CounterMetricFamily("solaris_exporter_disk_errors", 'kstat counters',
                                              labels=['driver', 'name', 'statistic',
                                                      'admin_name', 'admin_desc', 'host'])
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()

                for line in lines:
                    # Validate kstat line format before accessing elements (e.g., sderr:58:sd58,err:Transport Errors)
                    kstatkey, value = parse_kstat_line(line)
                    if kstatkey is None:
                        continue
                    module = kstatkey[0].replace('err', '')
                    # instance = kstatkey[1]
                    name = kstatkey[2].replace('_err', '')
                    statistic = kstatkey[3]

                    # resolve admin_name and admin_desc via dictionary
                    try:
                        admin_name = disk_dictionary[name][0]
                        admin_desc = disk_dictionary[name][1]
                    except KeyError:
                        admin_name = "unknown"
                        admin_desc = "unknown"

                    disk_errors.add_metric([module, name, statistic, admin_name, admin_desc,
                                            host_name], float(value))
            else:
                self.disk_er_collector_errors.inc()
                if task_timeouted:
                    self.disk_er_collector_timeouts.inc()
            yield disk_errors



class CpuLoadCollector(object):
    """
    CPU load average 1, 5, 15 min, cpu count
    """
    cpu_load_collector_run_time = Gauge('solaris_exporter_cpu_load_processing', 'Time spent processing request')

    def collect(self):
        with self.cpu_load_collector_run_time.time():
            worker_stat_cpu_load = GaugeMetricFamily('solaris_exporter_cpu_load',
                                                     'python psutil counters, system load avg.',
                                                     labels=['host', 'statistic'])
            cpuinfo = os.getloadavg()
            worker_stat_cpu_load.add_metric([host_name, 'load1m'], cpuinfo[0])
            worker_stat_cpu_load.add_metric([host_name, 'load5m'], cpuinfo[1])
            worker_stat_cpu_load.add_metric([host_name, 'load15m'], cpuinfo[2])
            cpuinfo = len(psutil.cpu_percent(interval=None, percpu=True))
            worker_stat_cpu_load.add_metric([host_name, 'vcpu'], cpuinfo)
        yield worker_stat_cpu_load


class CpuTimeCollector(object):
    """
    CPU time may be translated in percent later
    """
    cpu_time_collector_run_time = Gauge('solaris_exporter_cpu_time_processing', 'Time spent processing request')

    def collect(self):
        with self.cpu_time_collector_run_time.time():
            worker_stat_cpu_time = CounterMetricFamily('solaris_exporter_cpu_time',
                                                       'python psutil counters, CPU usage time.',
                                                       labels=['host', 'statistic'])
            cpuinfo = psutil.cpu_times(percpu=False)
            worker_stat_cpu_time.add_metric([host_name, 'user'], cpuinfo.user)
            worker_stat_cpu_time.add_metric([host_name, 'system'], cpuinfo.system)
            worker_stat_cpu_time.add_metric([host_name, 'idle'], cpuinfo.idle)
            #MisSpellFix Fixed typo in statistic label ('oiwait' -> 'iowait')
            worker_stat_cpu_time.add_metric([host_name, 'iowait'], cpuinfo.iowait)
        yield worker_stat_cpu_time


class MemCollector(object):
    """
    Memory and SWAP Stats
    """
    mem_collector_run_time = Gauge('solaris_exporter_MemCollector_processing', 'Time spent processing request')

    def collect(self):
        with self.mem_collector_run_time.time():
            worker_stat_mem = GaugeMetricFamily('solaris_exporter_memory_usage_bytes',
                                                'python psutil counters, Memory usage in bytes.',
                                                labels=['host', 'type', 'counter'])
            ram = psutil.virtual_memory()
            worker_stat_mem.add_metric([host_name, 'virtual', 'used'], ram.used)
            worker_stat_mem.add_metric([host_name, 'virtual', 'available'], ram.available)
            worker_stat_mem.add_metric([host_name, 'virtual', 'total'], ram.total)
            worker_stat_mem.add_metric([host_name, 'virtual', 'free'], ram.free)

            # try:
            #    swap = psutil.swap_memory()
            # except ValueError:
            # print('old version of psutil module, skipping swap stat, you need to update it to 5.9.0+ and run '
            #       'Python3.7')
            # see https://github.com/n27051538/solaris_exporter/issues/7
            swap = psutil_local_swap_memory()

            worker_stat_mem.add_metric([host_name, 'swap', 'total'], swap.total)
            worker_stat_mem.add_metric([host_name, 'swap', 'used'], swap.used)
            worker_stat_mem.add_metric([host_name, 'swap', 'free'], swap.free)
            worker_stat_mem.add_metric([host_name, 'swap', 'sin'], swap.sin)
            worker_stat_mem.add_metric([host_name, 'swap', 'sout'], swap.sout)

        yield worker_stat_mem


# this code is rewritten psutil.disk_partitions() due to bug with nfs mounted in local zones
# https://github.com/giampaolo/psutil/issues/1674
# later it was simplified as using cext.disk_partitions() in my code.

# from psutil import _psposix
# from psutil import _psutil_sunos as cext
# from psutil import _common
# disk_usage = _psposix.disk_usage
#
# def my_disk_partitions(all=False):
#     """Return system disk partitions.
#     This function is rewritten psutils.disk_partitions() due to its bug
#     with mounted NFS folders into solaris localzones. Now we have try-except OSError 'Not owner'
#     arround disk_usage()
#     """
#     retlist = []
#     partitions = cext.disk_partitions()
#     for partition in partitions:
#         device, mountpoint, fstype, opts = partition
#         if device == 'none':
#             device = ''
#         if not all:
#             try:
#                 if not disk_usage(mountpoint).total:
#                     continue
#             except OSError:
#                 continue
#
#         ntuple = _common.sdiskpart(device, mountpoint, fstype, opts)
#         retlist.append(ntuple)
#     return retlist

# This code is rewritten psutil.swap_memory() due to bug with swap -l in Solaris 11.4.41 due to
# changes in swap -l output. Also now we are ignoring swap device absence.
def psutil_local_swap_memory():
    """Report swap memory metrics."""
    page_size = os.sysconf('SC_PAGE_SIZE')
    sin, sout = cext.swap_mem()
    FNULL = open(os.devnull, 'w')
    p = subprocess.Popen(['/usr/bin/env', 'PATH=/usr/sbin:/sbin:%s' %
                          os.environ['PATH'], 'swap', '-l'],
                         stdout=subprocess.PIPE, stderr=FNULL)
    stdout, stderr = p.communicate()
    FNULL.close()
    stdout = stdout.decode('utf-8')
    total = free = 0
    #if p.returncode != 0:
        # do nothing
        # raise RuntimeError("'swap -l' failed (retcode=%s)" % p.returncode)
    if p.returncode == 0:
        lines = stdout.strip().split('\n')[1:]
        # if not lines:
        #    raise RuntimeError('no swap device(s) configured')
        for line in lines:
            try:
                line = line.split()
                t, f = line[3:5]
                total += int(int(t) * 512)
                free += int(int(f) * 512)
            except (IndexError, ValueError): 
                continue
    used = total - free

    try:
        percent = (float(used) / total) * 100
    except ZeroDivisionError:
        percent = 0.0

    sswap = namedtuple('sswap', ['total', 'used', 'free', 'percent', 'sin', 'sout'])
    return sswap(total, used, free, percent, sin * page_size, sout * page_size)


class DiskSpaceCollector(object):
    """
    Disk space stats
    Note that UFS inode info is NOT collected.
    """
    max_time_to_run = 4
    disk_space_collector_run_time = Gauge('solaris_exporter_diskspace_worker', 'Time spent processing request')

    def collect(self):
        with self.disk_space_collector_run_time.time():
            worker_stat_space = GaugeMetricFamily('solaris_exporter_diskspace_usage_bytes',
                                                  'python psutil counters, diskspace usage in bytes.',
                                                  labels=['host', 'statistic', 'mountpoint', 'device', 'fstype', ])

            # disk_partitions = my_disk_partitions(all=False)   # rewritten due to bug: https://github.com/giampaolo/psutil/issues/1674
            disk_partitions = cext.disk_partitions()
            ufs_total = 0
            zfs_total = 0
            for partition in disk_partitions:
                device, mountpoint, fstype, opts = partition
                if fstype not in ['zfs', 'ufs']:
                    continue
                if '/VARSHARE' in device:
                    continue
                try:
                    spaceinfo = psutil.disk_usage(mountpoint)
                except OSError:
                    continue

                if fstype == 'ufs':
                    ufs_total = ufs_total + spaceinfo.total

                worker_stat_space.add_metric([host_name, 'used', mountpoint, device, fstype], spaceinfo.used)
                worker_stat_space.add_metric([host_name, 'total', mountpoint, device, fstype], spaceinfo.total)
                worker_stat_space.add_metric([host_name, 'free', mountpoint, device, fstype], spaceinfo.free)
                worker_stat_space.add_metric([host_name, 'percent', mountpoint, device, fstype], spaceinfo.percent)
        yield worker_stat_space

        # zfs info from ps_util is wrong when getting quota in solaris zone, get if from 'df -k /'
        zfs_total = 0
        output, task_return_code, task_timeouted = run_shell_command('df -kFzfs /', self.max_time_to_run)
        if task_return_code == 0 and task_timeouted is False:
            lines = output.splitlines()
            try:
                line = lines[1] + lines[2]
            except IndexError:
                try:
                    line = lines[1]
                except IndexError:
                    line = ""
            zfs_root_string = line.split()
            try:
                zfs_total = float(zfs_root_string[1]) * 1024
            #CompFix Wrap multiple exception types in parentheses for Python 2/3 compatibility
            except (IndexError, ValueError):
                zfs_total = 0

        inventory_space_family = GaugeMetricFamily('solaris_exporter_inventory_diskspace_gb', 'diskspace inventory',
                                                   labels=['host'])

        if zonename != "global":
            # use for non-global zones
            inventory_space = ufs_total + zfs_total
        else:
            # use for global zones information from iostat -En
            inventory_space = 0
            for key in disk_dictionary:
                try:
                    value = float(disk_dictionary[key][2])
                #CompFix Wrap multiple exception types in parentheses for Python 2/3 compatibility
                except (IndexError, ValueError):
                    value = 0
                inventory_space = inventory_space + value
            if inventory_space == 0:
                inventory_space = ufs_total + zfs_total
        inventory_space = round(inventory_space / 1024 / 1024 / 1024, 1)
        inventory_space_family.add_metric([host_name], inventory_space)
        yield inventory_space_family


class CurTimeCollector(object):
    """
    current_time - For Dirty comparation with Prometheus server time.
    """

    def collect(self):
        cur_time_metric_family = CounterMetricFamily('solaris_exporter_current_time_seconds', 'Current time of system',
                                                     labels=[])
        cur_time_metric_family.add_metric([], time.time())
        yield cur_time_metric_family


class BuildInfoCollector(object):
    """
    Build and runtime version information for solaris_exporter.
    """

    def collect(self):
        build_info = GaugeMetricFamily(
            'solaris_exporter_build_info',
            'A metric with a constant \'1\' value labeled by version and python_version from which solaris_exporter was built.',
            labels=['version', 'python_version', 'host']
        )
        python_ver = '%d.%d.%d' % sys.version_info[:3]
        build_info.add_metric([exporter_version, python_ver, host_name], 1)
        yield build_info



class InventoryCPUCollector(object):
    """
    'inventory' cpu checker
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4
    inventory_cpu_collector_run_time = Gauge('solaris_exporter_inventory_vcpu_processing',
                                             'Time spent processing request')

    def collect(self):
        with self.inventory_cpu_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('/usr/sbin/psrinfo',
                                                                         self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                inventory_cpu_family = GaugeMetricFamily("solaris_exporter_inventory_vcpu",
                                                         'vcpu inventory information',
                                                         labels=['host'])
                cpus = 0
                for line in lines:
                    line = line.strip()
                    if any(s in line for s in ['on-line']):
                        cpus += 1
                inventory_cpu_family.add_metric([host_name], float(cpus))
                yield inventory_cpu_family


class InventoryMemCollector(object):
    """
    'inventory' mem checker
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4
    # cache heavy prtconf physical memory output for 600 seconds
    prtconf_cache_ttl_sec = 600
    #CompFix Define missing error and timeout counters referenced in collect()
    inventory_mem_collector_timeouts = Counter('solaris_exporter_inventory_memory_timeouts',
                                               'Number of times when collector ran' +
                                               ' more than ' + str(max_time_to_run) + ' seconds')
    inventory_mem_collector_errors = Counter('solaris_exporter_inventory_memory_errors',
                                             'Number of times when collector ran' +
                                             ' with errors')
    inventory_mem_collector_run_time = Gauge('solaris_exporter_inventory_memory_processing',
                                             'Time spent processing request')

    def __init__(self):
        # Protect cached prtconf memory value and timestamp across concurrent scrape threads
        self._lock = threading.Lock()
        self._run_lock = threading.Lock()
        self._cached_mem = 0
        self._last_prtconf_time = 0.0

    def collect(self):
        with self.inventory_mem_collector_run_time.time():

            inventory_mem_family = GaugeMetricFamily("solaris_exporter_inventory_memory_gb",
                                                     'mem inventory information',
                                                     labels=['host'])

            output, task_return_code, task_timeouted = run_shell_command(
                "/usr/bin/prctl -n zone.max-swap -t privileged -P " + str(os.getpid()),
                self.max_time_to_run)
            swap = 0
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                for line in lines:
                    line = line.strip()
                    if any(s in line for s in ['privileged']):
                        #CompFix Split on arbitrary whitespace instead of a single space
                        memkeyvalue = line.split()
                        try:
                            swap = memkeyvalue[2]
                            swap = round(float(swap) / 1024 / 1024 / 1024, 1)
                        #CompFix Wrap multiple exception types in parentheses for Python 2/3 compatibility
                        except (IndexError, ValueError):
                            swap = 0

            now = time.time()
            with self._lock:
                is_expired = (now - self._last_prtconf_time) >= self.prtconf_cache_ttl_sec

            # Refresh heavy prtconf only when TTL expires and no other thread is already running it
            if is_expired and self._run_lock.acquire(False):
                try:
                    output, task_return_code, task_timeouted = run_shell_command("/usr/sbin/prtconf",
                                                                                 self.max_time_to_run)
                    if task_return_code == 0 and task_timeouted is False:
                        parsed_mem = 0
                        lines = output.splitlines()
                        for line in lines:
                            line = line.strip()
                            if any(s in line for s in ['Megabytes']):
                                #CompFix Split on arbitrary whitespace instead of a single space
                                memkeyvalue = line.split()
                                try:
                                    parsed_mem = memkeyvalue[2]
                                    parsed_mem = round(float(parsed_mem) / 1024, 1)
                                #CompFix Wrap multiple exception types in parentheses for Python 2/3 compatibility
                                except (IndexError, ValueError):
                                    parsed_mem = 0
                        with self._lock:
                            self._cached_mem = parsed_mem
                            self._last_prtconf_time = time.time()
                    else:
                        self.inventory_mem_collector_errors.inc()
                        if task_timeouted:
                            self.inventory_mem_collector_timeouts.inc()
                finally:
                    self._run_lock.release()

            with self._lock:
                mem = self._cached_mem

            if swap == 0 or mem < swap:
                inventory_mem = mem
            else:
                inventory_mem = swap

            inventory_mem_family.add_metric([host_name], inventory_mem)
            yield inventory_mem_family


class InventoryOSinfoCollector(object):
    """
    Read OS info
    """
    InventoryOSinfoCollector_run_time = Gauge('solaris_exporter_inventory_osinfo_processing',
                                              'Time spent processing request')
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4

    def collect(self):
        with self.InventoryOSinfoCollector_run_time.time():
            pretty_name = "Solaris"
            uname_v = 'unknown'
            model = 'unknown'
            virttype = 'none'
            vmname = 'none'

            # pretty_name
            with open('/etc/release', 'r') as text_object:
                output = text_object.read()
                
            lines = output.splitlines()
            #CompFix Guard against IndexError if /etc/release is empty
            if lines:                
                pretty_name = lines[0].strip()

            inventory_os = GaugeMetricFamily("solaris_exporter_inventory_osinfo", 'os inventory information',
                                             labels=['host', 'pretty_name', 'uname_v', 'model', 'virttype', 'vmname'])

            # uname_v
            output, task_return_code, task_timeouted = run_shell_command("/usr/bin/uname -v",
                                                                         self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                #CompFix Guard against IndexError on empty uname output
                if lines:
                    uname_v = lines[0].strip()

            # model
            output, task_return_code, task_timeouted = run_shell_command("/usr/sbin/prtconf -b", self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                #CompFix Guard against IndexError on empty prtconf -b output
                if lines:
                    line = lines[0].strip()
                    modelkeyvalue = line.split(":")
                    try:
                        model = modelkeyvalue[1]
                        model = model.strip()
                        model = model.replace("SUNW,", "").replace("ORCL,", "")
                    except IndexError:
                        model = 'unknown'

            # virttype, vmname
            if zonename != "global":
                virttype = "SolarisZone"
                vmname = zonename
            else:
                ldom_name = 'unknown'
                output, task_return_code, task_timeouted = run_shell_command("/usr/sbin/virtinfo -ap",
                                                                             self.max_time_to_run)
                if task_return_code == 0 and task_timeouted is False:
                    lines = output.splitlines()
                    for line in lines:
                        line = line.strip()
                        if any(s in line for s in ['DOMAINNAME|name=']):
                            ldomkeyvalue = line.split("=")
                            try:
                                ldom_name = ldomkeyvalue[1]
                            except IndexError:
                                pass
                    if ldom_name != 'unknown' and ldom_name != 'primary':
                        virttype = "SolarisLDOM"
                        vmname = ldom_name
                    elif ldom_name == 'primary':
                        vmname = ldom_name
                        virttype = "none"

            inventory_os.add_metric([host_name, pretty_name, uname_v, model, virttype, vmname], 1)
            yield inventory_os


class UpTimeCollector(object):
    """
    uptime - for reboot alarming.
    """

    def collect(self):
        uptime_metric_family = CounterMetricFamily('solaris_exporter_uptime_seconds', 'uptime of system', labels=[])
        uptime_metric_family.add_metric([], time.time() - psutil.boot_time())
        yield uptime_metric_family


def get_pset_dictionary():
    """
    Returns pset dictionary: {'pset_num': 'cpu_count_in_pset'}, example:  {'0': '144'}
    """
    pset_dictionary = {}

    output, return_code, timeouted = run_shell_command("kstat -p -c misc unix::pset:ncpus", 5)
    lines = output.splitlines()
    for line in lines:
        # Validate kstat line format before accessing elements
        kstatkey, value = parse_kstat_line(line)
        if kstatkey is None:
            continue
        # kstatkey[0] always set to 'unix'
        pset_number = kstatkey[1]
        # kstatkey[2] always set to 'pset'
        # kstatkey[3] always set to 'ncpus'
        # value is cpu number in pset
        pset_dictionary[pset_number] = float(value)
    return pset_dictionary


class PerZoneCpuCollector(object):
    """
    Solaris Zones CPU Usage with processor sets info and zone activity stats
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 25
    per_zone_cpu_collector_timeouts = Counter('solaris_exporter_per_zone_cpu_timeouts',
                                              'Number of times when collector ran' +
                                              ' more than ' + str(max_time_to_run) + ' seconds')
    per_zone_cpu_collector_errors = Counter('solaris_exporter_per_zone_cpu_errors',
                                            'Number of times when collector ran with errors')
    per_zone_cpu_collector_run_time = Gauge('solaris_exporter_per_zone_cpu_processing', 'Time spent processing request')

    def collect(self):
        with self.per_zone_cpu_collector_run_time.time():
            per_zone_usage = CounterMetricFamily("solaris_exporter_per_zone_usage_total", 'kstat counters',
                                                 labels=['zone', 'statistic', 'stat_desc', 'pset', 'host'])
            per_zone_usage_dict = {}  # will be nested dict
            zonename_dict = {}
            zone_pset_dict = {}
            query = ''
            for counter in per_zone_cpu_counters_dictionary:
                query += "|^" + counter + "$"
            query = "-c zones cpu::/^sys_zone_*/:/(" + query[1:] + "|^zonename$)/"
            # print('kstat -p '+query)
            output, task_return_code, task_timeouted = run_shell_command('kstat -p ' + query, self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                for line in lines:
                    # Validate kstat line format before accessing elements
                    kstatkey, value = parse_kstat_line(line)
                    if kstatkey is None:
                        continue
                    # kstatkey[0]            # always set to 'cpu'
                    # kstatkey[1]            # zone_sys_number or cpu_number
                    # kstatkey[2]            # 'sys_zone_21' or 'sys_zone_accum' or 'sys_zone_pset_0_accum'
                    if kstatkey[2].startswith('sys_zone_pset_'):
                        zone_pset_number = re.sub(r'sys_zone_pset_([0-9]+)_accum', r'\1', kstatkey[2])
                        zone_sys_number = kstatkey[1]
                        zone_pset_dict[zone_sys_number] = zone_pset_number
                        continue
                    elif kstatkey[2] == 'sys_zone_accum':
                        continue
                    zone_sys_number = re.sub(r'^sys_zone_([0-9]+)$', r'\1', kstatkey[2])
                    statistic = kstatkey[3]
                    if statistic == 'zonename':
                        zonename_dict[zone_sys_number] = value
                        continue
                    # create new nested dictionary for zone_sys_name, or preserve it if it exists
                    per_zone_usage_dict[zone_sys_number] = per_zone_usage_dict.get(zone_sys_number, {})
                    # add value to nested dictionary of statistic for zone_sys_name
                    per_zone_usage_dict[zone_sys_number][statistic] = \
                        per_zone_usage_dict[zone_sys_number].get(statistic, 0.0) + float(value)
                # evacuate stored in dictionaries info into metrics
                for zone_sys_number in per_zone_usage_dict.keys():
                    local_zone_name = zonename_dict.get(zone_sys_number, 'sys_zone_' + zone_sys_number)
                    pset_number = zone_pset_dict.get(zone_sys_number, 'unknown')
                    cpus_in_pset = pset_dictionary.get(pset_number, 0)
                    for statistic in per_zone_usage_dict[zone_sys_number].keys():
                        stat_desc = per_zone_cpu_counters_dictionary.get(statistic, 'unknown')
                        value = per_zone_usage_dict.get(zone_sys_number, {}).get(statistic, 0.0)
                        if statistic in ['cpu_nsec_kernel', 'cpu_nsec_user']:
                            statistic = statistic[9:]
                            try:
                                value = value / cpus_in_pset / 1000000000  # translate nsec in sec
                            except ZeroDivisionError:
                                value = 0
                        per_zone_usage.add_metric([local_zone_name, statistic, stat_desc, pset_number, host_name],
                                                  value)
                    per_zone_usage.add_metric([local_zone_name, 'cpus', 'cpu number in pset', pset_number, host_name],
                                              cpus_in_pset)
            else:
                self.per_zone_cpu_collector_errors.inc()
                if task_timeouted:
                    self.per_zone_cpu_collector_timeouts.inc()
        yield per_zone_usage


class PerZoneCapsCollector(object):
    """
    Solaris Zones Virtual Memory (SWAP) Resource Capping, current nprocs number in zones
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 25
    per_zone_caps_collector_timeouts = Counter('solaris_exporter_per_zone_caps_timeouts',
                                               'Number of times when collector ran' +
                                               ' more than ' + str(max_time_to_run) + ' seconds')
    per_zone_caps_collector_errors = Counter('solaris_exporter_per_zone_caps_errors',
                                             'Number of times when collector ran with errors')
    per_zone_caps_collector_run_time = Gauge('solaris_exporter_per_zone_caps_processing',
                                             'Time spent processing request')

    def collect(self):
        with self.per_zone_caps_collector_run_time.time():
            per_zone_caps = GaugeMetricFamily("solaris_exporter_per_zone_caps_total",
                                              'kstat counters about zone resources',
                                              labels=['zone', 'statistic', 'host'])
            per_zone_caps_dict = {}  # will be nested dict
            zonename_dict = {}
            query = "-c zone_caps caps::/^swapresv_zone_[0-9]+$/:/^(usage|value|zonename)$/ caps::/^nprocs_zone_[0-9]+$/:usage"
            # print('kstat -p '+query)
            output, task_return_code, task_timeouted = run_shell_command('kstat -p ' + query, self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                for line in lines:
                    # Validate kstat line format before accessing elements
                    kstatkey, value = parse_kstat_line(line)
                    if kstatkey is None:
                        continue
                    # kstatkey[0]            # always set to 'caps'
                    # kstatkey[1]            # zone_sys_number
                    # kstatkey[2]            # 'swapresv_zone_28' or 'nprocs_zone_18'
                    # kstatkey[3]            # 'zonename', 'usage' or 'value' text
                    zone_sys_number = kstatkey[1]

                    # Handle zonename before determining metric statistic
                    if kstatkey[3] == 'zonename':
                        zonename_dict[zone_sys_number] = value
                        continue

                    if kstatkey[2].startswith('nprocs_zone'):
                        statistic = 'nprocs_current'
                    elif kstatkey[3] == 'value':
                        statistic = 'swap_limit_bytes'
                    elif kstatkey[3] == 'usage':
                        statistic = 'swap_usage_bytes'
                    else:
                        # Skip unexpected kstat statistics to avoid UnboundLocalError
                        continue

                    # create new nested dictionary for zone_sys_name, or preserve it if it exists
                    per_zone_caps_dict[zone_sys_number] = per_zone_caps_dict.get(zone_sys_number, {})
                    # add value to nested dictionary of statistic for zone_sys_name
                    per_zone_caps_dict[zone_sys_number][statistic] = float(value)
                # evacuate stored in dictionaries info into metrics
                for zone_sys_number in per_zone_caps_dict.keys():
                    for statistic in per_zone_caps_dict[zone_sys_number].keys():
                        local_zone_name = zonename_dict.get(zone_sys_number, 'sys_zone_' + zone_sys_number)
                        value = per_zone_caps_dict.get(zone_sys_number, {}).get(statistic, 0.0)
                        per_zone_caps.add_metric([local_zone_name, statistic, host_name], value)
            else:
                self.per_zone_caps_collector_errors.inc()
                if task_timeouted:
                    self.per_zone_caps_collector_timeouts.inc()
        yield per_zone_caps


class FCinfoCollector(object):
    """
    FC links Multipath
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4
    fc_lun_collector_timeouts = Counter('solaris_exporter_fc_paths_timeouts',
                                        'timeouts')
    fc_lun_collector_errors = Counter('solaris_exporter_fc_paths_errors', 'Number of times when collector ran' +
                                      ' with errors')
    fc_lun_collector_run_time = Gauge('solaris_exporter_fc_paths_processing', 'Time spent processing request')

    def collect(self):
        with self.fc_lun_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('/usr/sbin/mpathadm list lu',
                                                                         self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                fc_lun = GaugeMetricFamily("solaris_exporter_fc_paths", '/usr/sbin/mpathadm list lu',
                                           labels=['device', 'stat', 'host'])
                fc_total_paths = {}
                fc_active_paths = {}
                #CompFix Initialize default device name before parsing mpathadm output
                device = "unknown"
                for line in lines:
                    content = line.strip()
                    if '/dev/rdsk/' in content:
                        device = re.sub(r'/dev/rdsk/(.*)s2', r'\1', content)
                    elif 'Total Path Count' in content:
                        content = content.split(':')
                        fc_total_paths[device] = content[1]
                    elif 'Operational Path Count:' in content:
                        content = content.split(':')
                        fc_active_paths[device] = content[1]
                    else:
                        device = "unknown"
                for device in fc_total_paths.keys():
                    if device == "unknown":
                        continue
                    fc_lun.add_metric([device, 'active', host_name], float(fc_active_paths.get(device, 0)))
                    fc_lun.add_metric([device, 'total', host_name], float(fc_total_paths.get(device, 0)))
                yield fc_lun
            else:
                self.fc_lun_collector_errors.inc()
                if task_timeouted:
                    self.fc_lun_collector_timeouts.inc()


class SVCSCollector(object):
    """
    'svcs -x' checker
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4
    svcs_x_collector_timeouts = Counter('solaris_exporter_svcs_x_timeouts',
                                        'timeouts')
    svcs_x_collector_errors = Counter('solaris_exporter_svcs_x_errors', 'Number of times when collector ran' +
                                      ' with errors')
    svcs_x_collector_run_time = Gauge('solaris_exporter_svcs_x_processing', 'Time spent processing request')

    def collect(self):
        with self.svcs_x_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('/usr/bin/svcs -x', self.max_time_to_run)

            svcs_x = GaugeMetricFamily(
                "solaris_exporter_svcs_x_failed_services",
                'failed services counter in svcs -x',
                labels=['host']
            )

            if task_return_code != 0 or task_timeouted:
                self.svcs_x_collector_errors.inc()
                if task_timeouted:
                    self.svcs_x_collector_timeouts.inc()
            else:
                svcs_fail = sum(1 for line in output.splitlines() if line.strip().startswith('svc:'))
                svcs_x.add_metric([host_name], float(svcs_fail))

            yield svcs_x
        


class FmadmCollector(object):
    """
    'fmadm faulty' checker
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 15
    fmadm_collector_timeouts = Counter('solaris_exporter_fmadm_timeouts',
                                       'timeouts')
    fmadm_collector_errors = Counter('solaris_exporter_fmadm_errors', 'Number of times when collector ran' +
                                     ' with errors')
    fmadm_collector_run_time = Gauge('solaris_exporter_fmadm_processing', 'Time spent processing request')

    def collect(self):
        with self.fmadm_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('/usr/bin/pfexec /usr/sbin/fmadm faulty',
                                                                         self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                fmadm = GaugeMetricFamily("solaris_exporter_fmadm_faults", 'faults in fmadm faulty',
                                          labels=['host'])
                faults = 0
                for line in lines:
                    if line.strip().startswith('TIME'):
                        faults += 1
                fmadm.add_metric([host_name], float(faults))
                yield fmadm
            else:
                self.fmadm_collector_errors.inc()
                if task_timeouted:
                    self.fmadm_collector_timeouts.inc()


class ZpoolCollector(object):
    """
    'zpool status' checker
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 4
    zpool_collector_timeouts = Counter('solaris_exporter_zpool_timeouts',
                                       'timeouts')
    zpool_collector_errors = Counter('solaris_exporter_zpool_errors', 'Number of times when collector ran' +
                                     ' with errors')
    zpool_collector_run_time = Gauge('solaris_exporter_zpool_processing', 'Time spent processing request')

    def collect(self):
        with self.zpool_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('/usr/sbin/zpool status',
                                                                         self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                zpool = GaugeMetricFamily("solaris_exporter_zpool_faults", 'faults in zpool status',
                                          labels=['host'])
                faults = 0
                for line in lines:
                    line = line.strip()
                    if any(s in line for s in ['FAILED', 'DEGRADED']):
                        faults += 1
                zpool.add_metric([host_name], float(faults))
                yield zpool
            else:
                self.zpool_collector_errors.inc()
                if task_timeouted:
                    self.zpool_collector_timeouts.inc()


class MetaStatCollector(object):
    """
    'metastat -a' checker
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 5
    metastat_collector_timeouts = Counter('solaris_exporter_metastat_timeouts',
                                          'timeouts')
    metastat_collector_errors = Counter('solaris_exporter_metastat_errors', 'Number of times when collector ran' +
                                        ' with errors')
    metastat_collector_run_time = Gauge('solaris_exporter_metastat_processing', 'Time spent processing request')

    def collect(self):
        with self.metastat_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('/usr/sbin/metastat -a',
                                                                         self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                metastat = GaugeMetricFamily("solaris_exporter_metastat_faults", 'faults in metastat',
                                             labels=['host'])
                faults = 0
                for line in lines:
                    line = line.strip()
                    if any(s in line for s in ['Needs maintenance', 'Last erred', 'Unavailable']):
                        faults += 1
                metastat.add_metric([host_name], float(faults))
                yield metastat
            else:
                self.metastat_collector_errors.inc()
                if task_timeouted:
                    self.metastat_collector_timeouts.inc()


class MetaDBCollector(object):
    """
    'metadb' checker
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 5
    metadb_collector_timeouts = Counter('solaris_exporter_metadb_timeouts',
                                        'timeouts')
    metadb_collector_errors = Counter('solaris_exporter_metadb_errors', 'Number of times when collector ran' +
                                      ' with errors')
    metadb_collector_run_time = Gauge('solaris_exporter_metadb_processing', 'Time spent processing request')

    def collect(self):
        with self.metadb_collector_run_time.time():
            output, task_return_code, task_timeouted = run_shell_command('/usr/sbin/metadb',
                                                                         self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                metadb = GaugeMetricFamily("solaris_exporter_metadb_faults", 'faults in metadb',
                                           labels=['host'])
                faults = 0
                for line in lines:
                    flags_part = line.split('/dev/')[0]
                    if any(s in flags_part for s in ['W', 'D', 'M']):
                        faults += 1
                metadb.add_metric([host_name], float(faults))
                yield metadb
            else:
                self.metadb_collector_errors.inc()
                if task_timeouted:
                    self.metadb_collector_timeouts.inc()


class PrtdiagCollector(object):
    """
    'prtdiag' checker
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 50
    # cache prtdiag result for 600 seconds regardless of Prometheus scrape_interval (prtdiag is heavy)
    cache_ttl_sec = 600
    prtdiag_collector_timeouts = Counter('solaris_exporter_prtdiag_timeouts', 'timeouts')
    prtdiag_collector_run_time = Gauge('solaris_exporter_prtdiag_processing', 'Time spent processing request')

    def __init__(self):
        # Protect TTL timestamp and cached prtdiag state across concurrent scrape threads
        self._lock = threading.Lock()
        self._run_lock = threading.Lock()
        self._last_run_time = 0.0
        self._return_code = 0

    def collect(self):
        now = time.time()
        with self._lock:
            is_expired = (now - self._last_run_time) >= self.cache_ttl_sec

        # Non-blocking acquire ensures only one thread runs heavy prtdiag when TTL expires
        if is_expired and self._run_lock.acquire(False):
            try:
                with self.prtdiag_collector_run_time.time():
                    prtdiag_output, rc, timeouted = run_shell_command('/usr/sbin/prtdiag -v',
                                                                      self.max_time_to_run)
                    if timeouted:
                        self.prtdiag_collector_timeouts.inc()
                        rc = 100
                    with self._lock:
                        self._return_code = rc
                        self._last_run_time = time.time()
            finally:
                self._run_lock.release()

        with self._lock:
            rc = self._return_code

        prtdiag = GaugeMetricFamily("solaris_exporter_prtdiag_rc", 'prtdiag return code', labels=['host'])
        prtdiag.add_metric([host_name], float(rc))
        yield prtdiag


class TextFileCollector(object):
    """
    Read Input from a textfile to include in output. Thanks to Marcel Peter
    """
    TextFileCollector_run_time = Gauge('solaris_exporter_textfile_processing', 'Time spent processing request')

    def collect(self):
        with self.TextFileCollector_run_time.time():
            fpath = text_file_path
            fnames = glob(os.path.join(fpath, '*.prom'))
            for file_name_r in fnames:
                try:
                    with open(file_name_r, 'r') as text_object:
                        output = text_object.read()
                    for family in text_string_to_metric_families(output):
                        yield family
                except Exception as e:
                    print('Failed to parse textfile ' + file_name_r + ': ' + str(e))


class LdomsLsCollector(object):
    """
    Read input from 'ldm list' command
    """
    # timeout how match seconds is allowed to collect data
    max_time_to_run = 3
    ldom_collector_timeouts = Counter('solaris_exporter_ldom_collector_timeouts',
                                      'Number of times when ldom collector ran' +
                                      ' more than ' + str(max_time_to_run) + ' seconds')
    ldom_collector_errors = Counter('solaris_exporter_ldom_collector_errors',
                                    'Number of times when ldom collector ran with errors')
    ldom_collector_run_time = Gauge('solaris_exporter_ldom_collector_processing',
                                    'Time spent processing request')

    def collect(self):
        with self.ldom_collector_run_time.time():
            ldoms = GaugeMetricFamily("solaris_exporter_ldoms",
                                      'ldoms counters',
                                      labels=['ldom', 'statistic', 'host'])
            output, task_return_code, task_timeouted = run_shell_command('/usr/sbin/ldm list -p', self.max_time_to_run)
            if task_return_code == 0 and task_timeouted is False:
                lines = output.splitlines()
                for line in lines:
                    keyvalue = line.split("|")
                    if not keyvalue:
                        continue
                    if keyvalue[0].startswith('VERSION '):
                        ldm_version = keyvalue[0].split(" ")[1].split(".")
                        # TODO: compatible version check here, tested for VERSION 1.21
                        # if float(ldm_version[0]) != 1 and float(ldm_version[1]) != 21:
                        #     print("Version " + ldm_version[0] + "." + ldm_version[1] + " is not tested with 'ldm list'")
                        #     self.ldom_collector_errors.inc()
                        #     break
                        continue
                    if keyvalue[0] == "DOMAIN":
                        # DOMAIN|name=dom50|state=active|flags=-n----|cons=5001|ncpu=88|mem=182536110080|util=5.7|uptime=17930944|norm_util=5.7
                        # Parse key=value pairs into a dictionary to avoid rigid index dependencies
                        domain_data = {}
                        for item in keyvalue[1:]:
                            if "=" in item:
                                k, v = item.split("=", 1)
                                domain_data[k] = v

                        ldom_name = domain_data.get("name")
                        if not ldom_name:
                            # Skip malformed domain entries without a name
                            continue

                        ldom_state = domain_data.get("state", "")
                        if ldom_state == "active":
                            ldom_state = 0
                        elif ldom_state == "bound":
                            ldom_state = 1
                        elif ldom_state == "inactive":
                            ldom_state = 2
                        else:
                            ldom_state = 3

                        # ldom flags is coded flag-state of domain, see comments
                        ldom_flags = 0
                        # Pad flags string to at least 6 characters to safely prevent IndexError
                        ldom_flags_all = domain_data.get("flags", "").ljust(6, "-")

                        # should be not less then 4 - number of flag variants per position
                        ldom_flags_code_base = 10

                        # Column 1 - Starting or stopping domains:
                        #               s starting or stopping
                        if ldom_flags_all[0] == 's':
                            ldom_flags = ldom_flags + 1
                        ldom_flags = ldom_flags * ldom_flags_code_base

                        # Column 2 - Domain status:
                        #           n normal
                        #           t transition
                        #           d  degraded  domain  that  cannot  be started due to missing resources
                        if ldom_flags_all[1] == 'n':
                            ldom_flags = ldom_flags + 1
                        elif ldom_flags_all[1] == 't':
                            ldom_flags = ldom_flags + 2
                        elif ldom_flags_all[1] == 'd':
                            ldom_flags = ldom_flags + 3
                        ldom_flags = ldom_flags * ldom_flags_code_base

                        # Column 3 - Reconfiguration status:
                        #           d delayed reconfiguration
                        #           r memory dynamic reconfiguration
                        if ldom_flags_all[2] == 'd':
                            ldom_flags = ldom_flags + 1
                        elif ldom_flags_all[2] == 'r':
                            ldom_flags = ldom_flags + 2
                        ldom_flags = ldom_flags * ldom_flags_code_base

                        # Column 4 - Control domain
                        #           c control domain
                        if ldom_flags_all[3] == 'c':
                            ldom_flags = ldom_flags + 1
                        ldom_flags = ldom_flags * ldom_flags_code_base

                        # Column 5 - Service domain
                        #           v virtual I/O service domain
                        if ldom_flags_all[4] == 'v':
                            ldom_flags = ldom_flags + 1
                        ldom_flags = ldom_flags * ldom_flags_code_base

                        # Column 6 - Migration status
                        #           s source domain in a migration
                        #           t target domain in a migration
                        #           e error occurred during a migration
                        if ldom_flags_all[5] == 's':
                            ldom_flags = ldom_flags + 1
                        elif ldom_flags_all[5] == 't':
                            ldom_flags = ldom_flags + 2
                        elif ldom_flags_all[5] == 'e':
                            ldom_flags = ldom_flags + 3

                        ldom_cons = domain_data.get("cons", "")
                        if ldom_cons == "UART":
                            ldom_cons = -1
                        elif ldom_cons == "":
                            ldom_cons = 0

                        ldom_ncpu = domain_data.get("ncpu", "")
                        if ldom_ncpu == "":
                            ldom_ncpu = 0
                        ldom_mem = domain_data.get("mem", "")
                        if ldom_mem == "":
                            ldom_mem = 0
                        ldom_util = domain_data.get("util", "")
                        if ldom_util == "":
                            ldom_util = "-1"
                        ldom_uptime = domain_data.get("uptime", "")
                        if ldom_uptime == "":
                            ldom_uptime = "-1"
                        ldom_norm_util = domain_data.get("norm_util", "")
                        if ldom_norm_util == "":
                            ldom_norm_util = "-1"

                        # print("ldom " + ldom_name + " uptime '" + ldom_uptime + "'")
                        try:
                            ldoms.add_metric([ldom_name, "ncpu", host_name], float(ldom_ncpu))
                            ldoms.add_metric([ldom_name, "mem", host_name], float(ldom_mem))
                            ldoms.add_metric([ldom_name, "util", host_name], float(ldom_util))
                            ldoms.add_metric([ldom_name, "uptime_seconds", host_name], float(ldom_uptime))
                            ldoms.add_metric([ldom_name, "norm_util", host_name], float(ldom_norm_util))
                            ldoms.add_metric([ldom_name, "state", host_name], float(ldom_state))
                            ldoms.add_metric([ldom_name, "flags", host_name], float(ldom_flags))
                            ldoms.add_metric([ldom_name, "console_port", host_name], float(ldom_cons))
                        except ValueError:
                            # Increment error counter if numeric conversion fails on unexpected field format
                            self.ldom_collector_errors.inc()
                            continue

            else:
                self.ldom_collector_errors.inc()
                if task_timeouted:
                    self.ldom_collector_timeouts.inc()
        yield ldoms


try:
    # Python 2.7
    from BaseHTTPServer import HTTPServer
    from SocketServer import ThreadingMixIn
except ImportError:
    # Python 3
    from http.server import HTTPServer
    from socketserver import ThreadingMixIn

from prometheus_client import MetricsHandler


class _ThreadingSimpleServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    #SslFix Allow immediate port reuse on exporter restart
    allow_reuse_address = True


#SslFix Enable ECDHE key exchange on older Python 2.7 / OpenSSL 1.0.2 builds (e.g., Solaris 11.3 SPARC T3)
# where SSLContext lacks set_ecdh_curve() and disables ECDHE ciphers by default.
# Falls back gracefully on platforms where OpenSSL was built without EC curves (Solaris 11.3 stock OpenSSL).
def _enable_legacy_openssl_ecdhe(ctx):
    if hasattr(ctx, 'set_ecdh_curve'):
        try:
            ctx.set_ecdh_curve('prime256v1')
            return
        except Exception:
            pass

    # Fallback for Python 2.7 builds without SSLContext.set_ecdh_curve():
    # In CPython 2.7 (_ssl.c), PySSLContext stores the native OpenSSL (SSL_CTX *) pointer
    # immediately after the PyObject header (ob_refcnt + ob_type -> offset 2 * sizeof(void*)).
    try:
        import ctypes
        import ctypes.util

        ssl_lib_path = ctypes.util.find_library('ssl') or 'libssl.so.1.0.0'
        crypto_lib_path = ctypes.util.find_library('crypto') or 'libcrypto.so.1.0.0'
        libssl = ctypes.CDLL(ssl_lib_path)
        libcrypto = ctypes.CDLL(crypto_lib_path)

        ptr_size = ctypes.sizeof(ctypes.c_void_p)
        ssl_ctx_ptr = ctypes.c_void_p.from_address(id(ctx) + 2 * ptr_size).value
        if not ssl_ctx_ptr:
            return

        # Try OpenSSL 1.0.2+ automatic curve selection: SSL_CTX_set_ecdh_auto(ctx, 1) -> ctrl(94, 1, NULL)
        libssl.SSL_CTX_ctrl.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]
        libssl.SSL_CTX_ctrl.restype = ctypes.c_long
        SSL_CTRL_SET_ECDH_AUTO = 94
        if libssl.SSL_CTX_ctrl(ssl_ctx_ptr, SSL_CTRL_SET_ECDH_AUTO, 1, None) == 1:
            return

        # Explicit prime256v1 (NID_X9_62_prime256v1 = 415) fallback
        NID_X9_62_prime256v1 = 415
        libcrypto.EC_KEY_new_by_curve_name.argtypes = [ctypes.c_int]
        libcrypto.EC_KEY_new_by_curve_name.restype = ctypes.c_void_p
        libcrypto.EC_KEY_free.argtypes = [ctypes.c_void_p]
        SSL_CTRL_SET_TMP_ECDH = 4

        ec_key = libcrypto.EC_KEY_new_by_curve_name(NID_X9_62_prime256v1)
        if ec_key:
            try:
                libssl.SSL_CTX_ctrl(ssl_ctx_ptr, SSL_CTRL_SET_TMP_ECDH, 0, ec_key)
            finally:
                libcrypto.EC_KEY_free(ec_key)
    except Exception:
        # Never break startup on platforms that do not need or support ctypes OpenSSL fallback
        pass


#SslFix Wrap listening socket for mutual TLS across Python 2.7, 3.3, and 3.7
def _wrap_mtls_socket(sock, certfile, keyfile, cafile):
    if hasattr(ssl, 'SSLContext'):
        proto = getattr(ssl, 'PROTOCOL_TLS_SERVER', None)
        if proto is None:
            proto = getattr(ssl, 'PROTOCOL_TLSv1_2', ssl.PROTOCOL_SSLv23)
        ctx = ssl.SSLContext(proto)
        if hasattr(ssl, 'OP_NO_SSLv2'):
            ctx.options |= ssl.OP_NO_SSLv2
        if hasattr(ssl, 'OP_NO_SSLv3'):
            ctx.options |= ssl.OP_NO_SSLv3
        if hasattr(ssl, 'OP_NO_TLSv1'):
            ctx.options |= ssl.OP_NO_TLSv1
        if hasattr(ssl, 'OP_NO_TLSv1_1'):
            ctx.options |= ssl.OP_NO_TLSv1_1
        #SslFix Prefer modern ECDHE+AEAD ciphers where available, while allowing AES256-GCM-SHA384 on Solaris 11.3
        _enable_legacy_openssl_ecdhe(ctx)
        if hasattr(ctx, 'set_ciphers'):
            try:
                ctx.set_ciphers(
                    'ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:'
                    'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:'
                    'ECDHE-RSA-AES256-SHA384:ECDHE-RSA-AES128-SHA256:'
                    'AES256-GCM-SHA384:AES128-GCM-SHA256:'
                    '!aNULL:!eNULL:!MD5:!RC4:!3DES'
                )
            except Exception:
                pass
        ctx.load_cert_chain(certfile=certfile, keyfile=keyfile)
        ctx.load_verify_locations(cafile=cafile)
        ctx.verify_mode = ssl.CERT_REQUIRED
        return ctx.wrap_socket(
            sock,
            server_side=True,
            do_handshake_on_connect=False,
        )
    proto = getattr(ssl, 'PROTOCOL_TLSv1_2', ssl.PROTOCOL_SSLv23)
    return ssl.wrap_socket(
        sock,
        keyfile=keyfile,
        certfile=certfile,
        server_side=True,
        cert_reqs=ssl.CERT_REQUIRED,
        ssl_version=proto,
        ca_certs=cafile,
        do_handshake_on_connect=False,
    )



def start_http_server(port, addr='', registry=REGISTRY, certfile='', keyfile='', cafile=''):
    """Starts an HTTP server for prometheus metrics as a daemon thread"""

    def my_http_error_handler(request, client_address):
        #SslFix Include exception details so TLS handshake failures are distinguishable from broken pipes
        err = sys.exc_info()[1]
        print('Request from ' + client_address[0] + ':' + str(client_address[1]) + ' dropped: ' + str(err))

    CustomMetricsHandler = MetricsHandler.factory(registry)

    #SslFix Run TLS handshake inside the request worker thread so accept() cannot block
    class _MTLSHandler(CustomMetricsHandler):
        def setup(self):
            CustomMetricsHandler.setup(self)
            if hasattr(self.connection, 'do_handshake'):
                self.connection.do_handshake()

    if any([certfile, keyfile, cafile]):
        if not all([certfile, keyfile, cafile]):
            raise ValueError(
                'Incomplete mTLS configuration: SOLARIS_EXPORTER_SSL_CERT, '
                'SOLARIS_EXPORTER_SSL_KEY, and SOLARIS_EXPORTER_SSL_CA must all be set'
            )
        #SslFix Validate certificate, key, and CA files exist and are readable before binding socket
        for env_name, file_path in (
            ('SOLARIS_EXPORTER_SSL_CERT', certfile),
            ('SOLARIS_EXPORTER_SSL_KEY', keyfile),
            ('SOLARIS_EXPORTER_SSL_CA', cafile),
        ):
            if not os.path.isfile(file_path):
                raise ValueError('mTLS file for ' + env_name + ' does not exist: ' + file_path)
            if not os.access(file_path, os.R_OK):
                raise ValueError('mTLS file for ' + env_name + ' is not readable: ' + file_path)

    httpd = _ThreadingSimpleServer((addr, port), _MTLSHandler)
    if any([certfile, keyfile, cafile]):
        httpd.socket = _wrap_mtls_socket(httpd.socket, certfile, keyfile, cafile)
    httpd.handle_error = my_http_error_handler
    t = threading.Thread(target=httpd.serve_forever)
    t.daemon = True
    t.start()
    return httpd

if __name__ == '__main__':
    assert psutil.SUNOS, 'This program is for Solaris OS only. See installation doc in its header'
    host_name = socket.gethostname()

    # this will be refreshed once in dictionaries_refresh_interval_sec
    disk_dictionary = get_disk_dictionary()
    pset_dictionary = get_pset_dictionary()

    # collectors enabled for all zones:
    collectors = [
        BuildInfoCollector(),
        InventoryOSinfoCollector(),
        InventoryMemCollector(),
        InventoryCPUCollector(),
        CurTimeCollector(),
        UpTimeCollector(),
        NetworkCollector(),
        DiskSpaceCollector(),
        SVCSCollector(),
        TextFileCollector(),
    ]

    zones, rc, timeouted = run_shell_command('/usr/sbin/zoneadm list -icp', 3)
    nzones = 0
    if rc == 0 and not timeouted:
        zones = zones.splitlines()
        for line in zones:
            zone = line.split(':')
            if len(zone) < 2: continue
            # print(zone)
            zone = zone[1]
            if zone != "global":
                nzones += 1

    ldoms, rc, timeouted = run_shell_command('/usr/sbin/ldm list -p', 3)
    if rc == 0 and not timeouted and ldoms != "":
        collectors.extend([
            LdomsLsCollector(),
        ])

    zonename, rc, timeouted = run_shell_command('/usr/bin/zonename', 3)
    zonename = zonename.strip()
    if zonename == "global":
        collectors.extend([
            CpuLoadCollector(),
            CpuTimeCollector(),
            MemCollector(),
            DiskIOCollector(),
            DiskErrorCollector(),
            ZpoolCollector(),
        ])
        # Register hardware/storage/SVM collectors only if their binaries exist on the system
        optional_global_collectors = (
            ('/usr/sbin/mpathadm', FCinfoCollector),
            ('/usr/sbin/fmadm', FmadmCollector),
            ('/usr/sbin/prtdiag', PrtdiagCollector),
            ('/usr/sbin/metadb', MetaDBCollector),
            ('/usr/sbin/metastat', MetaStatCollector),
        )
        for bin_path, collector_cls in optional_global_collectors:
            if os.path.exists(bin_path) and os.access(bin_path, os.X_OK):
                collectors.append(collector_cls())

    # enable zone collectors only if global zones have localzones or we are running inside localzone
    if nzones > 0 or zonename != "global":
        collectors.extend([
            PerZoneCpuCollector(),
            PerZoneCapsCollector(),
        ])

    # start webserver and register selected collectors in prometheus.client library
    #SslFix Pass optional mTLS cert/key/CA paths; plain HTTP stays active when unset
    httpd = start_http_server(
        exporter_port,
        addr=exporter_addr,
        certfile=ssl_certfile,
        keyfile=ssl_keyfile,
        cafile=ssl_cafile,
    )
    for c in collectors:
        REGISTRY.register(c)

    # Graceful shutdown handler for SIGTERM (Solaris SMF svcadm disable) and SIGINT
    stop_event = threading.Event()

    def _shutdown_handler(signum, frame):
        stop_event.set()

    signal.signal(signal.SIGTERM, _shutdown_handler)
    signal.signal(signal.SIGINT, _shutdown_handler)

    while not stop_event.is_set():
        # Wait is interrupted immediately when SIGTERM or SIGINT arrives
        stop_event.wait(dictionaries_refresh_interval_sec)
        if stop_event.is_set():
            break
        # this will be refresh dicts once in dictionaries_refresh_interval_sec
        new_disk_dictionary = get_disk_dictionary()
        if new_disk_dictionary:
            disk_dictionary = new_disk_dictionary               #prevent rewriting by empty dict
        new_pset_dictionary = get_pset_dictionary()
        if new_pset_dictionary:
            pset_dictionary = new_pset_dictionary               #prevent rewriting by empty dict

    print("\nExit Requested\n")
    httpd.shutdown()
    httpd.server_close()
