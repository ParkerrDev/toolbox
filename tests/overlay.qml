// Disposable IPC host for the actual Toolbox overlay, with Omarchy's UI imports.
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
  id: host
  property var menu: null
  property var component: Qt.createComponent(Quickshell.env("TOOLBOX_QML"))
  function hide(id) {
    if (menu) menu.destroy()
    menu = null
  }

  IpcHandler {
    target: "shell"
    function summon(id: string, payload: string): string {
      if (id !== "io.github.parkerrdev.toolbox" || host.menu) return "unknown"
      if (host.component.status !== Component.Ready) return host.component.errorString()
      host.menu = host.component.createObject(null, {
        shell: host, runtime: Quickshell.env("TOOLBOX_RUNTIME")
      })
      host.menu.open(payload)
      return "ok"
    }
    function step(): string {
      if (!host.menu) return "closed"
      if (!host.menu.ready) return "busy"
      const page = host.menu.page
      return [page.title, page.mode, page.size, host.menu.current.name, page.error].join("|")
    }
  }
}
