// One-shot KWin helper for Vita3K's controller-inaccessible update notice.
// It closes only the update notice and never the emulator or game window.

function normalized(value) {
    return value === undefined || value === null ? "" : String(value).toLowerCase();
}

const windows = workspace.stackingOrder;
for (let index = windows.length - 1; index >= 0; --index) {
    const window = windows[index];
    const isVita3K = normalized(window.resourceClass).includes("vita3k") ||
        normalized(window.resourceName).includes("vita3k");
    if (isVita3K && normalized(window.caption) === "update available" &&
            window.closeable) {
        window.closeWindow();
        break;
    }
}
