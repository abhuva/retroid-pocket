#!/usr/bin/bash
# Build pinned ES-DE 3.5.0 with the RP6 collection-only, automatic smart
# collections, grid/carousel navigation, global collection search, the
# marquee-aware game-title fallback, and isolated direct-drag carousel touch.

set -euo pipefail
export GIT_PAGER=cat

expected_model='Retroid Pocket 6'
source_commit=50e4b600ae533d772bae3ff880d11a09b05dbe84
source_url=https://gitlab.com/es-de/emulationstation-de.git
build_root=${HOME}/retroid-pocket-build/es-de-3.5.0-collections-only
source_dir=${build_root}/source
patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-collections-only.patch
smart_collections_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-smart-collections.patch
collection_order_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-collection-order.patch
grid_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-grid-paging.patch
row_navigation_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-grid-row-navigation.patch
carousel_five_jump_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-carousel-five-jump.patch
global_search_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-global-search.patch
global_search_menu_scale_fix_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-global-search-menu-scale-fix.patch
marquee_title_fallback_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-marquee-title-fallback.patch
gamelist_touch_patch_file=${HOME}/retroid-pocket-tools/es-de-3.5-gamelist-touch.patch

if [[ $(uname -m) != aarch64 ]]; then
    echo 'This builder is only for the inspected ARM64 Armada system.' >&2
    exit 1
fi
if ! tr -d '\0' </proc/device-tree/model | grep -Fq "${expected_model}"; then
    echo 'This builder is only for the inspected Retroid Pocket 6.' >&2
    exit 1
fi
if [[ ! -f ${patch_file} ]]; then
    echo "Missing patch: ${patch_file}" >&2
    exit 1
fi
if [[ ! -f ${smart_collections_patch_file} ]]; then
    echo "Missing patch: ${smart_collections_patch_file}" >&2
    exit 1
fi
if [[ ! -f ${collection_order_patch_file} ]]; then
    echo "Missing patch: ${collection_order_patch_file}" >&2
    exit 1
fi
if [[ ! -f ${grid_patch_file} ]]; then
    echo "Missing patch: ${grid_patch_file}" >&2
    exit 1
fi
if [[ ! -f ${row_navigation_patch_file} ]]; then
    echo "Missing patch: ${row_navigation_patch_file}" >&2
    exit 1
fi
if [[ ! -f ${carousel_five_jump_patch_file} ]]; then
    echo "Missing patch: ${carousel_five_jump_patch_file}" >&2
    exit 1
fi
if [[ ! -f ${global_search_patch_file} ]]; then
    echo "Missing patch: ${global_search_patch_file}" >&2
    exit 1
fi
if [[ ! -f ${global_search_menu_scale_fix_patch_file} ]]; then
    echo "Missing patch: ${global_search_menu_scale_fix_patch_file}" >&2
    exit 1
fi
if [[ ! -f ${marquee_title_fallback_patch_file} ]]; then
    echo "Missing patch: ${marquee_title_fallback_patch_file}" >&2
    exit 1
fi
if [[ ! -f ${gamelist_touch_patch_file} ]]; then
    echo "Missing patch: ${gamelist_touch_patch_file}" >&2
    exit 1
fi
if ! command -v podman >/dev/null; then
    echo 'Podman is required but is not installed.' >&2
    exit 1
fi

mkdir -p "${build_root}"
if [[ ! -d ${source_dir}/.git ]]; then
    if [[ -e ${source_dir} ]]; then
        echo "Refusing to replace unexpected path: ${source_dir}" >&2
        exit 1
    fi
    git clone --no-tags "${source_url}" "${source_dir}"
    git -C "${source_dir}" checkout --detach "${source_commit}"
else
    actual_commit=$(git -C "${source_dir}" rev-parse HEAD)
    if [[ ${actual_commit} != "${source_commit}" ]]; then
        echo "Unexpected ES-DE source commit: ${actual_commit}" >&2
        exit 1
    fi
fi

# Return the reusable source tree to the pinned baseline by removing only the
# patches managed by this script. Reversing in dependency order avoids treating
# later edits to the same files as unexpected source changes.
unapply_managed_patch() {
    local label=$1
    local managed_patch=$2
    shift 2
    if git -C "${source_dir}" apply "$@" --reverse --check "${managed_patch}"; then
        git -C "${source_dir}" apply "$@" --reverse "${managed_patch}"
    elif git -C "${source_dir}" apply "$@" --check "${managed_patch}"; then
        :
    else
        echo "Could not establish the applied state of ${label}: ${managed_patch}" >&2
        exit 1
    fi
}

unapply_managed_patch 'gamelist touch patch' "${gamelist_touch_patch_file}"
unapply_managed_patch 'marquee title-fallback patch' "${marquee_title_fallback_patch_file}"
unapply_managed_patch 'collection-order patch' "${collection_order_patch_file}"
unapply_managed_patch 'smart-collections patch' "${smart_collections_patch_file}"
unapply_managed_patch 'global-search menu-scale fix' "${global_search_menu_scale_fix_patch_file}" --recount
unapply_managed_patch 'global-search patch' "${global_search_patch_file}" --recount
unapply_managed_patch 'carousel five-jump patch' "${carousel_five_jump_patch_file}"
unapply_managed_patch 'grid row-navigation patch' "${row_navigation_patch_file}"
unapply_managed_patch 'grid-paging patch' "${grid_patch_file}"
unapply_managed_patch 'collection-only patch' "${patch_file}"

if ! git -C "${source_dir}" diff --quiet --exit-code; then
    echo 'Refusing to build because unmanaged source changes remain after patch removal.' >&2
    git -C "${source_dir}" status --short >&2
    exit 1
fi

if git -C "${source_dir}" apply --check "${patch_file}"; then
    git -C "${source_dir}" apply "${patch_file}"
elif git -C "${source_dir}" apply --reverse --check "${patch_file}"; then
    echo 'Collection-only patch is already applied.'
else
    echo 'Source tree differs from both the pristine and expected patched state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --check "${grid_patch_file}"; then
    git -C "${source_dir}" apply "${grid_patch_file}"
elif git -C "${source_dir}" apply --reverse --check "${grid_patch_file}"; then
    echo 'Grid-paging patch is already applied.'
else
    echo 'Source tree differs from both the pristine and expected grid-patched state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --check "${row_navigation_patch_file}"; then
    git -C "${source_dir}" apply "${row_navigation_patch_file}"
elif git -C "${source_dir}" apply --reverse --check "${row_navigation_patch_file}"; then
    echo 'Grid row-navigation patch is already applied.'
else
    echo 'Source tree differs from both the pristine and expected row-navigation state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --check "${carousel_five_jump_patch_file}"; then
    git -C "${source_dir}" apply "${carousel_five_jump_patch_file}"
elif git -C "${source_dir}" apply --reverse --check "${carousel_five_jump_patch_file}"; then
    echo 'Carousel five-jump patch is already applied.'
else
    echo 'Source tree differs from both the pristine and expected carousel-patched state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --recount --check "${global_search_patch_file}"; then
    git -C "${source_dir}" apply --recount "${global_search_patch_file}"
elif git -C "${source_dir}" apply --recount --reverse --check "${global_search_patch_file}"; then
    echo 'Global-search patch is already applied.'
else
    echo 'Source tree differs from both the pristine and expected global-search state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --recount --check "${global_search_menu_scale_fix_patch_file}"; then
    git -C "${source_dir}" apply --recount "${global_search_menu_scale_fix_patch_file}"
elif git -C "${source_dir}" apply --recount --reverse --check "${global_search_menu_scale_fix_patch_file}"; then
    echo 'Global-search menu-scale fix is already applied.'
else
    echo 'Source tree differs from both the pre-fix and expected menu-scale-fix state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --check "${smart_collections_patch_file}"; then
    git -C "${source_dir}" apply "${smart_collections_patch_file}"
elif git -C "${source_dir}" apply --reverse --check "${smart_collections_patch_file}"; then
    echo 'Smart-collections patch is already applied.'
else
    echo 'Source tree differs from both the pre-smart-collections and expected patched state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --check "${collection_order_patch_file}"; then
    git -C "${source_dir}" apply "${collection_order_patch_file}"
elif git -C "${source_dir}" apply --reverse --check "${collection_order_patch_file}"; then
    echo 'Collection-order patch is already applied.'
else
    echo 'Source tree differs from both the pre-collection-order and expected patched state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --check "${marquee_title_fallback_patch_file}"; then
    git -C "${source_dir}" apply "${marquee_title_fallback_patch_file}"
elif git -C "${source_dir}" apply --reverse --check "${marquee_title_fallback_patch_file}"; then
    echo 'Marquee title-fallback patch is already applied.'
else
    echo 'Source tree differs from both the pre-title-fallback and expected patched state.' >&2
    exit 1
fi

if git -C "${source_dir}" apply --check "${gamelist_touch_patch_file}"; then
    git -C "${source_dir}" apply "${gamelist_touch_patch_file}"
elif git -C "${source_dir}" apply --reverse --check "${gamelist_touch_patch_file}"; then
    echo 'Gamelist touch patch is already applied.'
else
    echo 'Source tree differs from both the pre-touch and expected touch-patched state.' >&2
    exit 1
fi

git -C "${source_dir}" diff --check

podman run --rm --name rp6-esde-builder \
    --volume "${source_dir}:/src:Z" \
    --workdir /src \
    --env DEBIAN_FRONTEND=noninteractive \
    --env APPIMAGE_EXTRACT_AND_RUN=1 \
    docker.io/library/ubuntu:24.04 \
    /bin/bash -lc '
        set -euo pipefail
        apt-get update
        apt-get install -y --no-install-recommends \
            build-essential clang-format cmake file gettext git wget ca-certificates \
            libharfbuzz-dev libicu-dev libsdl2-dev libavcodec-dev libavfilter-dev \
            libavformat-dev libavutil-dev libfreeimage-dev libfreetype6-dev \
            libgit2-dev libcurl4-openssl-dev libpugixml-dev libasound2-dev \
            libbluetooth-dev libgl1-mesa-dev libpoppler-cpp-dev libpipewire-0.3-dev
        tools/create_AppImage_AArch64.sh
    '

artifact=${source_dir}/ES-DE_aarch64.AppImage
if [[ ! -s ${artifact} ]]; then
    echo 'Build completed without producing the expected AppImage.' >&2
    exit 1
fi
chmod 0755 "${artifact}"
file "${artifact}"
sha256sum "${artifact}"
echo "Artifact: ${artifact}"
