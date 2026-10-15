// Loaded only for the lifetime of one guarded Steam launch.
// Present the first Steam game window as borderless fullscreen and activate
// it, while leaving Steam dialogs, download prompts, Plasma, and ES-DE alone.
// KWin's true-fullscreen transition is not reliable for every Proton window;
// borderless + output-sized + keep-above avoids exposing the desktop panel.

let presentationApplied = false;

function normalized(value) {
    return value === undefined || value === null ? "" : String(value).toLowerCase();
}

function isSteamGameWindow(window) {
    const resourceClass = normalized(window.resourceClass);
    const resourceName = normalized(window.resourceName);
    return resourceClass.indexOf("steam_app_") === 0 ||
        resourceName.indexOf("steam_app_") === 0;
}

function keepPresented(window) {
    if (window === null || window === undefined) {
        return;
    }
    workspace.activeWindow = window;
    if (!window.noBorder) {
        workspace.slotWindowNoBorder();
    }
    if (!window.keepAbove) {
        workspace.slotWindowAbove();
    }
    workspace.raiseWindow(window);
}

function tryPresent(window) {
    if (presentationApplied || window === null || window === undefined) {
        return;
    }
    if (!isSteamGameWindow(window)) {
        return;
    }

    keepPresented(window);
    const area = workspace.clientArea(KWin.FullScreenArea, window);
    window.frameGeometry = {
        x: area.x,
        y: area.y,
        width: area.width,
        height: area.height
    };
    window.keepAboveChanged.connect(function() { keepPresented(window); });
    window.decorationChanged.connect(function() { keepPresented(window); });
    presentationApplied = true;
}

function watchWindow(window) {
    tryPresent(window);
    if (presentationApplied || window === null || window === undefined) {
        return;
    }
    window.windowClassChanged.connect(function() { tryPresent(window); });
    window.captionChanged.connect(function() { tryPresent(window); });
    window.readyForPaintingChanged.connect(function() { tryPresent(window); });
}

workspace.windowAdded.connect(watchWindow);
for (const window of workspace.stackingOrder) {
    watchWindow(window);
}
