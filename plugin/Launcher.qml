import QtQuick
import Quickshell
import qs.Ui

BarWidget {
  id: root
  moduleName: "io.github.parkerrdev.toolbox"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  function launch() {
    const payload = JSON.stringify({key: "choose"})
    if (bar?.shell && typeof bar.shell.toggle === "function" && bar.shell.toggle(moduleName, payload)) return
    Quickshell.execDetached(["omarchy-shell", "shell", "toggle", moduleName, payload])
  }

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰦭"
    tooltipText: "Toolbox"
    onPressed: root.launch()
  }
}
