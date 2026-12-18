# solaris_exporter

## Description
SPARC solaris exporter for Prometheus.   
Written by Alexander Golikov for collecting SPARC Solaris metrics for Prometheus.  
Tested on Solaris 11.3.25, 11.4.4, 11.4.41, 10u11(limited) SPARC.  
Also work on x86 platform, community-tested with Openindiana (x86) (OI-hipster-minimal-20201031.iso) and Solaris10u11. 

## versions
 - 2020 Jan 31. Initial  
 - 2020 Feb 04. Added UpTime in UpTimeCollector.  
 - 2020 Feb 09. Added DiskErrorCollector, ZpoolCollector, FmadmCollector, SVCSCollector, FCinfoCollector    
 - 2020 Dec 17. Added PrtdiagCollector, MetaStatCollector, MetaDBCollector
 - 2021 Jan 05. Added TextFileCollector, SVCSCollector now enabled for all zones (Thanks to Marcel Peter)
 - 2021 Mar 01. [Fixed](https://github.com/n27051538/solaris_exporter/issues/4) psutil version to 5.7.0 (something changed in the newer versions, have to time to look at)
 - 2022 Jan 24. Added support for Python 3.
 - 2022 Feb 04. Documentation update for support of Solaris 11.4.41.
 - 2022 Feb 05. [Fixed](https://github.com/n27051538/solaris_exporter/issues/7) support of Python 2.7 for Solaris 11.4.41.
 - 2022 May 04. Added LdomsLsCollector due to [discussion](https://github.com/n27051538/solaris_exporter/discussions/11).
 - 2025 Jan 16. Added InventoryCPUCollector, InventoryMemCollector, InventoryOSinfoCollector
                  - all for inventory requests in prometheus
 - 2026 Dec 16. Added two-way SSL (mutual TLS / mTLS) support for secure metrics scraping.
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
 - 2026 Dec 18. Reliability, caching, and runtime configuration improvements.
                RelFix  - Prevents UnboundLocalError on errors/timeouts in SVCSCollector and on unexpected kstat keys
                          in PerZoneCapsCollector;
                        - adds parse_kstat_line() helper to prevent IndexError across all kstat collectors and get_pset_dictionary();
                        - switches LdomsLsCollector to key=value dictionary parsing with flag padding and ValueError protection;
                        - fixes FNULL file descriptor leak on OSError, prevents UnicodeDecodeError via errors='replace', and uses
                          threading.Event for accurate timeout detection in run_shell_command();
                        - replaces scrape-counter caching in PrtdiagCollector with thread-safe 600s TTL caching (returning non-zero RC on timeout),
                          caches heavy prtconf output in InventoryMemCollector for 600s, and prevents overwriting cached dictionaries with empty dicts;
                        - registers FCinfoCollector, FmadmCollector, PrtdiagCollector, MetaDBCollector, and MetaStatCollector
                          only when their binaries exist and are executable on the system;
                        - catches malformed `.prom` file parsing errors in TextFileCollector without failing the entire scrape;
                        - validates existence and read permissions of mTLS certificate, key, and CA files before binding socket,
                          and enables legacy ECDHE curve negotiation for OpenSSL 1.0.2 (Solaris 11.3);
                        - adds SOLARIS_EXPORTER_PORT, SOLARIS_EXPORTER_ADDR, and SOLARIS_EXPORTER_TEXTFILE_PATH env vars
                          and graceful shutdown on SIGTERM/SIGINT.
    
    
## Provides:
  - Solaris Zones CPU Usage with processor sets info (PerZoneCpuCollector);
  - Solaris Zones Virtual Memory (SWAP) Resource Capping (PerZoneCapsCollector);
  - Common CPU stats (CpuTimeCollector);
  - Avg Load (CpuLoadCollector);
  - Disk IO (DiskIOCollector);
  - Disk Errors (DiskErrorCollector);
  - Disk Space (DiskSpaceCollector, requires 'file_dac_search' priv for solaris zones);
  - Memory Usage, swap-in, swap-out (MemCollector);
  - Network Interfaces (NetworkCollector);
  - Node time, uptime (CurTimeCollector, UpTimeCollector);
  - FC links Multipath (FCinfoCollector, /usr/sbin/mpathadm list lu);
  - System Services health via 'svcs -x' command (SVCSCollector);
  - Whole system health via 'fmadm faulty' (FmadmCollector), requires pfexec of '/usr/sbin/fmadm';
  - Zpool devices health via 'zpool status' command (ZpoolCollector);
  - `prtdiag -v` return code with 600s TTL caching (PrtdiagCollector);
  - Solaris Volume Manager disk status (MetaStatCollector, MetaDBCollector);
  - Get info from text files `*.prom` in folder provided by `SOLARIS_EXPORTER_TEXTFILE_PATH` (TextFileCollector);
  - LDOM info via 'ldm list' (LdomsLsCollector), requires auth 'solaris.ldoms.read';
  - Inventory information (InventoryCPUCollector, InventoryMemCollector, InventoryOSinfoCollector, DiskSpaceCollector);
  - Optional mutual TLS (mTLS / two-way SSL) authentication for Prometheus scraping (via `SOLARIS_EXPORTER_SSL_*` env vars).

## Environment Variables

All configuration parameters are optional and controlled via environment variables:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `SOLARIS_EXPORTER_ADDR` | `0.0.0.0` | Bind IP address for the HTTP/HTTPS listener. |
| `SOLARIS_EXPORTER_PORT` | `9100` | TCP port listened by the exporter. |
| `SOLARIS_EXPORTER_TEXTFILE_PATH` | `/opt/solaris_exporter/` | Directory scanned for `*.prom` textfile metrics. |
| `SOLARIS_EXPORTER_SSL_CERT` | `""` (disabled) | Path to the exporter server certificate file (PEM). |
| `SOLARIS_EXPORTER_SSL_KEY` | `""` (disabled) | Path to the exporter server private key file (PEM). |
| `SOLARIS_EXPORTER_SSL_CA` | `""` (disabled) | Path to the trusted CA certificate file used to verify Prometheus client certificates. |

> **Note:** If none of `SOLARIS_EXPORTER_SSL_*` variables are set, the exporter serves metrics over plain HTTP. If only a subset of the three SSL variables is defined, or if any file is missing/unreadable, the exporter raises a `ValueError` at startup.


## Grafana dashboard.
Dashboard config is located in file grafana-dashboard-solaris.json  
Pic1
![](sol-exporter-graph1.jpg)
Pic2
![](sol-exporter-graph2.jpg)

## Installation. 
To use this exporter you need Python2.7 or Python3.x and its modules prometheus_client, psutil.
 
### Solaris 10u11:  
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
    # Install gcc5core  
        /opt/csw/bin/pkgutil -y -i gcc5core  
    # Install Python module prometheus_client  
        # Python 2.7  
            /opt/csw/bin/pip2.7 install prometheus_client==0.7.1
            # Note than current versions of prometheus_client (0.14.1 +) for some reasons not works with Python 2.7, 
            # that is why I fixed its version to 0.7.1, it is tested.                      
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
 
 
#### Solaris 11.4.4 (this way works with Python 2.7):  
    # Setup proxy vars to have access to internet  
        export http_proxy=http://proxy.example.com:3128  
        export https_proxy=http://proxy.example.com:3128  
    # Install Python 2.7 module prometheus_client  
        pip-2.7 install prometheus_client==0.7.1
        # Note than current versions of prometheus_client (0.14.1 +) for some reasons not works with Python 2.7, 
        # that is why I fixed its version to 0.7.1, it is tested.  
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
 
 
#### Solaris 11.4.41 (this way works with Python 3.7):  
    # Setup proxy vars to have access to internet  
            export http_proxy=http://proxy.example.com:3128  
            export https_proxy=http://proxy.example.com:3128  
    # Install Python 3.7 module prometheus_client  
            pip-3.7 install prometheus_client  
            # tested with version 0.13.1, to install this version you may run
            # pip-3.7 install prometheus_client==0.13.1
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


## SMF, Roles, Deployment. 
 - Create user and group '**monitor**'
 - Run **'./solaris_exporter_smf.sh'** to create '**prometheus/solaris_exporter**' service.
 - The best way to do all installation tasks on all nodes is Ansible. See tasks file install_solaris_exporter.yml as an example for creating role. You have to create Role and add all declared variables to it.
 
 
## Prometheus configuration (SSL is supported)
    rule_files:
       - 'alerts.solaris.yml'
    scrape_configs:
      - job_name: 'solaris_exporter'
        scrape_interval: 60s
        scrape_timeout:  50s
        metrics_path: /
        # scheme: http
        scheme: https
        tls_config:
            # Verifying remote identity
            ca_file:     prom-client-ca
            # this server name is written to cert
            server_name: node_exporter
            # Asserting our identity
            cert_file:   prometheus_cert_signed
            key_file:    prometheus_key
        file_sd_configs:
          - files:
            - 'inventory/static/hosts.yml'
            - 'inventory/static/hosts/*.yml'
            - 'inventory/dynamic/solaris/*.yml'
        relabel_configs:
          - source_labels: [os]                      #force this job if os label is 'solaris'
            regex: '^solaris.*'
            target_label: jobs
            replacement: solaris_exporter
          - source_labels: [jobs]                    #pick up config if it has 'solaris_exporter' in comma-separated list in label 'jobs', drop if not
            regex: '(.*,|^)solaris_exporter(,.*|$)'
            action: keep
          - regex: '^jobs$'                          #drop unused label 'jobs'
            action: labeldrop
          - source_labels: [__address__]             #save ip address into 'ip' label
            regex: '(.*)(:.*)?'
            replacement: '$1'
            target_label: ip
          - source_labels: [__address__]             #add port if it is absent in target, save ip:port to '__param_target' label
            regex: (.*)(:.*)?
            replacement: ${1}:9100
            target_label: __param_target
          - source_labels: [__param_target]          #copy '__param_target' label to 'instance' label
            target_label: instance
          - source_labels: [__param_target]          #copy '__param_target' label to '__address__' label
            target_label: __address__
