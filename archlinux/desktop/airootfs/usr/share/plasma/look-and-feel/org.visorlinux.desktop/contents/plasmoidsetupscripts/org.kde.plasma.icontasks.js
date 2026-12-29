applet.currentConfigGroup = ["General"];
applet.writeConfig("launchers", [
    "applications:systemsettings.desktop",
    "applications:org.kde.dolphin.desktop",
    "applications:firefox.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:visor-guide.desktop",
].join(","));
applet.reloadConfig();
