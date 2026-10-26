// Loaded briefly after a Miracast connection becomes active. ES-DE has already
// returned from the background toggle by then, so bring its existing window
// above Network Displays without changing either application's geometry.

function normalized(value) {
    return value === undefined || value === null ? "" : String(value).toLowerCase();
}

function isEsdeWindow(window) {
    const identity = [
        window.resourceClass,
        window.resourceName,
        window.caption
    ].map(normalized).join(" ");
    return identity.indexOf("es-de") !== -1 || identity.indexOf("es de") !== -1;
}

for (const window of workspace.stackingOrder) {
    if (isEsdeWindow(window)) {
        workspace.activeWindow = window;
        workspace.raiseWindow(window);
    }
}
