#!/bin/bash
# CI test for installer/cyberdeck-hwcheck: mocked lspci for NVIDIA, AMD-only,
# Intel-only, hybrid, old NVIDIA, unknown and empty machines. Checks the chosen
# kernel and packages, and that detection failure never blocks (always 6.12).
set -u
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
H=${ROOT}/installer/cyberdeck-hwcheck
T=${ROOT}/tests/hwcheck
tmp=$(mktemp -d); trap 'rm -rf "${tmp}"' EXIT
fail=0
export CYBERDECK_CHASSIS=desktop CYBERDECK_TOUCH=no CYBERDECK_NVIDIA_POLICY_FILE=${ROOT}/installer/nvidia-kernel-policy
printf 'vendor_id\t: AuthenticAMD\n' > "${tmp}/amd"
printf 'vendor_id\t: GenuineIntel\n' > "${tmp}/intel"
expect() { # name cpu kernel nvidia prime package-substrings...
	name=$1; cpu=$2; kernel=$3; nv=$4; prime=$5; shift 5
	out=$(CYBERDECK_LSPCI_FILE=${T}/${name}.lspci CYBERDECK_CPUINFO_FILE=${tmp}/${cpu} "${H}" --plan)
	det=$(CYBERDECK_LSPCI_FILE=${T}/${name}.lspci CYBERDECK_CPUINFO_FILE=${tmp}/${cpu} "${H}" --detect)
	for want in "KERNEL=${kernel}" "NVIDIA_DRIVER=${nv}" "PRIME_OFFLOAD=${prime}"; do
		printf '%s\n' "${out}" | grep -qx "${want}" || { echo "FAIL ${name}: wanted ${want}"; printf '%s\n' "${out}"; fail=1; }
	done
	pk=$(printf '%s\n' "${out}" | sed -n 's/^PACKAGES=//p')
	for p in "$@"; do
		case "${p}" in
			!*) case " ${pk} " in *" ${p#!} "*) echo "FAIL ${name}: must not install ${p#!} (${pk})"; fail=1 ;; esac ;;
			*) case " ${pk} " in *" ${p} "*) ;; *) echo "FAIL ${name}: missing ${p} (${pk})"; fail=1 ;; esac ;;
		esac
	done
	echo "ok ${name}: kernel ${kernel} nvidia=${nv} prime=${prime} packages: ${pk}"
	: "${det}"
}
policy=$(tr -d ' \n' < "${ROOT}/installer/nvidia-kernel-policy")
nvkernel=6.12; [ "${policy}" = 7.3 ] && nvkernel=7.3
expect nvidia-only intel "${nvkernel}" yes no nvidia-driver intel-microcode firmware-iwlwifi '!firmware-amd-graphics'
expect amd-only amd 7.3 no no amd64-microcode firmware-amd-graphics firmware-mediatek '!nvidia-driver' '!intel-microcode'
expect intel-only intel 7.3 no no intel-microcode firmware-iwlwifi '!nvidia-driver' '!amd64-microcode'
expect hybrid intel "${nvkernel}" yes yes nvidia-driver intel-microcode firmware-realtek
expect nvidia-old intel 6.12 yes no nvidia-driver
expect unknown intel 6.12 no no
expect empty unknown 6.12 no no '!nvidia-driver' '!intel-microcode' '!amd64-microcode'
# the apply path (dry run, no root needed) must run clean for every fixture: no shell errors,
# the plan's packages are named, and a missing network or tool never fails --install-time.
for f in nvidia-only amd-only intel-only hybrid nvidia-old unknown empty; do
	cpu=intel; [ "${f}" = amd-only ] && cpu=amd
	out=$(CYBERDECK_LSPCI_FILE=${T}/${f}.lspci CYBERDECK_CPUINFO_FILE=${tmp}/${cpu} "${H}" --dry-run --install-time 2>&1); rc=$?
	if [ "${rc}" != 0 ] || printf '%s\n' "${out}" | grep -q -E 'command not found|unbound variable|syntax error'; then
		echo "FAIL ${f}: apply dry run"; printf '%s\n' "${out}"; fail=1
	fi
	want=$(CYBERDECK_LSPCI_FILE=${T}/${f}.lspci CYBERDECK_CPUINFO_FILE=${tmp}/${cpu} "${H}" --plan | sed -n 's/^PACKAGES=//p')
	for p in ${want}; do
		printf '%s\n' "${out}" | grep -q "${p}" || { echo "FAIL ${f}: apply dry run does not mention ${p}"; fail=1; }
	done
done
# touchscreen and laptop detection
CYBERDECK_LSPCI_FILE=${T}/amd-only.lspci CYBERDECK_CPUINFO_FILE=${tmp}/amd CYBERDECK_CHASSIS=laptop CYBERDECK_TOUCH=yes "${H}" --detect | grep -qx 'CHASSIS=laptop' || { echo "FAIL laptop"; fail=1; }
CYBERDECK_LSPCI_FILE=${T}/amd-only.lspci CYBERDECK_CPUINFO_FILE=${tmp}/amd CYBERDECK_TOUCH=yes "${H}" --detect | grep -qx 'TOUCHSCREEN=yes' || { echo "FAIL touch"; fail=1; }
# missing lspci / unreadable input must still give a plan (never block)
CYBERDECK_LSPCI_FILE=/nonexistent CYBERDECK_CPUINFO_FILE=/nonexistent "${H}" --plan | grep -qx 'KERNEL=6.12' || { echo "FAIL no-lspci"; fail=1; }
# the policy file only allows the two known values
case "${policy}" in 7.3|6.12) ;; *) echo "FAIL policy value ${policy}"; fail=1 ;; esac
# structure: image ships 6.12 only, tool never installs an -unsigned kernel, Calamares runs the step after unpackfs
grep -q -- '-unsigned' "${H}" || { echo "FAIL unsigned guard"; fail=1; }
grep -q "Package: .* linux-base linux-base-" "${H}" || { echo "FAIL pin must cover linux-base (7.3 PreDepends linux-base >= 4.17 from backports)"; fail=1; }
grep -q 'cyberdeck-hwcheck.log' "${H}" || { echo "FAIL log path"; fail=1; }
grep -q 'shellprocess@hwcheck' "${ROOT}/installer/calamares/settings.conf" || { echo "FAIL calamares step"; fail=1; }
awk '/^  - unpackfs/ { u = NR } /shellprocess@hwcheck/ && !/^#/ { h = NR } END { exit !(u && h && h > u) }' "${ROOT}/installer/calamares/settings.conf" || { echo "FAIL hwcheck must run after unpackfs"; fail=1; }
if cat "${ROOT}/packages/amd64/"*.list.chroot | grep -v '^[[:space:]]*#' | grep -q 'linux-image-7\|linux-headers-7\|backports'; then
	echo "FAIL the image package lists must not pull the 7.x kernel (live ISO stays on 6.12)"; fail=1
fi
"${H}" --self-test >/dev/null || { echo "FAIL self-test"; fail=1; }
[ "${fail}" = 0 ] && echo "hwcheck checks passed"
exit "${fail}"
