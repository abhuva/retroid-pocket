// One-shot KWin helper used by the Vita3K controller exit guard.
// Close only a window that identifies itself as Vita3K and leave Plasma,
// ES-DE, Steam, and every other application untouched.

function normalized(value) {
    return value === undefined || value === null ? "" : String(value).toLowerCase();
}

function isVita3KWindow(window) {
    return normalized(window.resourceClass).includes("vita3k") ||
        normalized(window.resourceName).includes("vita3k");
}

const windows = workspace.stackingOrder;
for (let index = windows.length - 1; index >= 0; --index) {
    const window = windows[index];
    // Closing the Qt main window lets Vita3K stop the running title and save
    // its own state. Do not independently close the renderer window as well.
    if (isVita3KWindow(window) &&
            normalized(window.caption).startsWith("vita3k") &&
            window.closeable) {
        window.closeWindow();
        break;
    }
}
