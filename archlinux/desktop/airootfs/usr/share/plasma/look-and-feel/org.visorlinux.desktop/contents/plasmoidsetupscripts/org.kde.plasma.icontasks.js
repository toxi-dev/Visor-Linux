applet.currentConfigGroup = ["General"];
applet.writeConfig("launchers", [
    "applications:systemsettings.desktop",
    "applications:org.kde.dolphin.desktop",
    "applications:firefox.desktop",
].join(","));
applet.reloadConfig();
