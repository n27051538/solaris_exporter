#!/usr/bin/bash
user=monitor
profile_name=Prometheus

uid0_commands="
/usr/sbin/fmadm
/usr/sbin/nvmeadm
/usr/sbin/raidctl
/usr/sbin/zlogin
/usr/bin/cat
"
# Also add priv 'file_dac_search': 'df -h' will be able to view zone filesystems
# Also add auth 'solaris.ldoms.read': 'ldm list' will be able to view domain info

os_rel=$(uname -r)

# Clean up temporary files in /etc/security on any script exit
cleanup() {
    rm -f "/etc/security/exec_attr.tmp.$$" "/etc/security/prof_attr.tmp.$$"
}
trap cleanup EXIT INT TERM

# Refresh name-service cache on Solaris 10 (Solaris 11 profiles(1) updates cache automatically)
RefreshCacheSol10() {
    if svcs -H svc:/system/name-service-cache:default >/dev/null 2>&1; then
        svcadm restart -s svc:/system/name-service-cache:default
    fi
}

function RemoveRole {
    usermod -K "defaultpriv-=file_dac_search,sys_config" -K "limitpriv=" -A "-solaris.ldoms.read" "${user}" 2>/dev/null
    usermod -K "defaultpriv+=basic" "${user}" 2>/dev/null
    usermod -P "${current_profiles}" "${user}"

    if [[ "${os_rel}" == "5.11" ]]; then
        profiles -p "${profile_name}" -S >/dev/null 2>&1
    fi

    # Clean legacy /etc/security/exec_attr and prof_attr on both Solaris 10 and 11
    local tmp_exec="/etc/security/exec_attr.tmp.$$"
    if grep -v "^${profile_name}:" /etc/security/exec_attr > "${tmp_exec}"; then
        echo "Removing all \"${profile_name}\" entries from /etc/security/exec_attr"
        cat "${tmp_exec}" > /etc/security/exec_attr
    else
        echo "Failed to filter /etc/security/exec_attr"
        exit 3
    fi
    rm -f "${tmp_exec}"

    local tmp_prof="/etc/security/prof_attr.tmp.$$"
    if grep -v "^${profile_name}:" /etc/security/prof_attr > "${tmp_prof}"; then
        echo "Removing all \"${profile_name}\" entries from /etc/security/prof_attr"
        cat "${tmp_prof}" > /etc/security/prof_attr
    else
        echo "Failed to filter /etc/security/prof_attr"
    fi
    rm -f "${tmp_prof}"

    chmod 644 /etc/security/prof_attr /etc/security/exec_attr
    chown root:sys /etc/security/prof_attr /etc/security/exec_attr

    RefreshCacheSol10
    echo "Current profiles of ${user} user is: ${current_profiles}"
}

function InstallRole {
    if [[ "${os_rel}" == "5.11" ]]; then
        # Native RBAC management for Solaris 11 (writes to /etc/security/prof_attr.d and exec_attr.d)
        {
            echo "set desc=\"User could run some monitoring commands\""
            for uid0_command in ${uid0_commands}; do
                if [[ ! -x "${uid0_command}" ]]; then
                    echo "Warning: command \"${uid0_command}\" not found or not executable. skipping" >&2
                    continue
                fi
                echo "add cmd=${uid0_command}"
                echo "set uid=0"
                echo "end"
                echo "\"${profile_name}::solaris:cmd:::${uid0_command}:uid=0\" configured via profiles(1)" >&2
            done
            echo "commit"
            echo "exit"
        } | profiles -p "${profile_name}"
    else
        # Classic RBAC file management for Solaris 10 (requires 'suser' policy field)
        for uid0_command in ${uid0_commands}; do
            if [[ ! -x "${uid0_command}" ]]; then
                echo "Warning: command \"${uid0_command}\" not found or not executable. skipping"
                continue
            fi

            cmd_string="${profile_name}:suser:cmd:::${uid0_command}:uid=0"
            if grep "^${cmd_string}$" /etc/security/exec_attr >/dev/null; then
                echo "role cmd \"${cmd_string}\" is already in /etc/security/exec_attr. skipping"
            else
                echo "${cmd_string}" >> /etc/security/exec_attr
                echo "\"${cmd_string}\" added in /etc/security/exec_attr"
            fi
        done

        profile_string="${profile_name}:::User could run some monitoring commands"
        if grep "^${profile_string}$" /etc/security/prof_attr >/dev/null ; then
            echo "role attr \"${profile_string}\" is already in /etc/security/prof_attr. skipping"
        else
            echo "${profile_string}" >> /etc/security/prof_attr
            echo "\"${profile_string}\" added in /etc/security/prof_attr"
        fi
    fi

    if [[ -z "${current_profiles}" ]] ; then
        current_profiles="${profile_name}"
    else
        current_profiles="${profile_name},${current_profiles}"
    fi

    usermod -P "${current_profiles}" "${user}"
    usermod -K "defaultpriv+=basic,file_dac_search,sys_config" -K "limitpriv=" -A "+solaris.ldoms.read" "${user}"
    RefreshCacheSol10
    echo "Current profiles of ${user} user is: ${current_profiles}"
}

if [[ "$(uname)" != "SunOS" ]] ; then echo "Only for Solaris"; exit 1; fi
if [[ ! "$(/usr/xpg4/bin/id -u)" == "0" ]] ; then echo "Only root can run this script"; exit 2; fi

if ! id "${user}" >/dev/null 2>&1; then
    echo "Error: user '${user}' does not exist"
    exit 5
fi

current_profiles=$(profiles "${user}" | sed 's/^[[:space:]]*//' | egrep -v "^${user}:$|^All$|^Basic Solaris User$|^${profile_name}$")
current_profiles=$(echo "${current_profiles}" | paste -sd, -)

if [[ "$1" == "install" ]] ; then
    InstallRole
elif [[ "$1" == "remove" ]] ; then
    RemoveRole
else
    echo "Usage: $0 {install|remove}"
    exit 4
fi