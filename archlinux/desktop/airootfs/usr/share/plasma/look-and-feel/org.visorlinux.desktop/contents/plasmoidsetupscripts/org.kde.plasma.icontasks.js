applet.currentConfigGroup = ["General"];
applet.writeConfig("launchers", [
    "applications:systemsettings.desktop",
    "applications:org.kde.dolphin.desktop",
    "applications:org.cyphra.browser.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:visor-guide.desktop",
].join(","));
applet.reloadConfig();
