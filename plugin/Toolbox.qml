import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Item {
  id: root
  property var shell: null
  property var manifest: null
  property string runtime: (Quickshell.env("XDG_DATA_HOME") || Quickshell.env("HOME") + "/.local/share") + "/omarchy-toolbox"
  property bool opened: false
  readonly property bool ready: panel.contentRevealed && !busy && (field.activeFocus || editor.activeFocus)
  property bool busy: true
  property bool recording: false
  property bool alternate: false
  property var request: ({})
  property var page: ({})
  property var rows: []
  readonly property bool editing: ["text", "password", "edit"].includes(page.mode)
  readonly property bool multiline: page.mode === "text"
  readonly property bool timing: page.mode === "timer"
  readonly property color ink: Commons.Color.menu.text
  readonly property color accent: Commons.Color.menu.selectedText
  readonly property int pad: Style.spacing.rowPaddingX
  readonly property int rowHeight: Math.max(Style.space(38), Style.font.body + 2 * Style.spacing.lg)
  readonly property int available: Math.max(rowHeight, panel.height - Style.gapsOut * 2 - card.contentTopInset - card.contentBottomInset)
  readonly property var current: rows[list.currentIndex] || ({})
  property real start: 0
  property int elapsed: 0
  property bool paused: false

  Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function open(payloadJson) {
    if (opened) return
    try { request = JSON.parse(payloadJson || "{}") } catch (e) { request = {} }
    if (!request.key) request.key = "choose"
    opened = true
    busy = true
    engine.running = true
    Qt.callLater(function() { field.forceActiveFocus() })
  }

  function close() {
    opened = false
    engine.running = false
    page = {}
    rows = []
    field.clear()
    editor.clear()
  }

  function dismiss() {
    close()
    if (shell) shell.hide(manifest ? manifest.id : "io.github.parkerrdev.toolbox")
  }

  function receive(next) {
    recording = false
    if (next.close) {
      if (next.message) Quickshell.execDetached(["notify-send", "-a", "Toolbox", "Toolbox", next.message])
      dismiss()
      return
    }
    alternate = false
    const first = !page.title
    const ahead = first ? field.text : ""
    page = next
    busy = false
    field.text = multiline ? "" : (ahead || next.value || "")
    editor.text = multiline ? (next.value || ahead) : ""
    body.contentY = 0
    filter()
    if (timing) resetClock()
    Qt.callLater(function() {
      if (!opened) return
      const input = multiline ? editor : field
      input.forceActiveFocus()
      if (next.value && !next.error && !ahead) input.selectAll()
      if (next.focus) list.currentIndex = Math.max(0, rows.findIndex(r => r.name === next.focus))
      list.positionViewAtIndex(list.currentIndex, ListView.Contain)
    })
  }

  function send(id, value) {
    if (busy || !id) return
    busy = true
    if (page.capture && (id === "run" || id === "0")) recording = true
    const input = multiline ? editor.text : page.quickWidth ? field.text : ""
    engine.write(JSON.stringify({id: id, value: value === undefined ? input : value}) + "\n")
  }

  function filter() {
    const all = page.rows || []
    const query = editing ? "" : field.text.trim().toLowerCase()
    const words = query.split(/\s+/)
    rows = !query ? all : all.filter(r => {
      const haystack = (r.name + " " + r.detail + " " + r.terms).toLowerCase().replace(/[-_]/g, " ")
      return words.every(word => haystack.includes(word.replace(/[-_]/g, " ")))
    })
    if (query && page.catalog) {
      const score = r => {
        let name = r.name.toLowerCase()
        if (name === query || r.terms.split(" ").includes(query.replace(/ /g, "-"))) return 0
        if (words.every(w => name.includes(w))) return name.startsWith(query) ? 1 : 2
        return 3
      }
      rows = rows.slice().sort((a,b) => score(a) - score(b))
    }
    list.currentIndex = rows.length ? 0 : -1
    list.positionViewAtBeginning()
  }

  function accept() {
    if (timing) toggleClock()
    else if (alternate) send(current.id)
    else if (editing) send("submit", multiline ? editor.text : field.text)
    else if (page.browser && /^(\/|~\/)/.test(field.text)) send("path", field.text)
    else send(current.id)
  }

  function back() {
    if (busy || !page.back || page.fatal) dismiss()
    else send("back")
  }

  function resetClock() {
    start = Date.now()
    elapsed = 0
    paused = false
  }

  function toggleClock() {
    if (paused) start = Date.now() - elapsed * 1000
    paused = !paused
  }

  function clockText() {
    let value = page.up ? elapsed : Math.max(0, page.seconds - elapsed)
    return [Math.floor(value / 3600), Math.floor(value / 60) % 60, value % 60]
      .map(n => String(n).padStart(2, "0")).join(":")
  }

  Timer {
    interval: 250
    repeat: true
    running: root.timing && !root.paused && root.opened
    onTriggered: {
      root.elapsed = Math.floor((Date.now() - root.start) / 1000)
      if (!root.page.up && root.elapsed >= root.page.seconds) {
        root.paused = true
        Quickshell.execDetached(["notify-send", "-a", "Toolbox", root.page.title, strings.t("timeUp")])
      }
    }
  }

  Process {
    id: engine
    command: ["python3", "-I", "-B", decodeURIComponent(String(Qt.resolvedUrl("flow.py")).slice(7)), root.runtime]
    stdinEnabled: true
    onStarted: write(JSON.stringify(root.request) + "\n")
    stdout: SplitParser {
      onRead: function(data) {
        if (root.opened) root.receive(JSON.parse(data))
      }
    }
    onExited: {
      if (root.opened) root.receive({title:"Toolbox", error:strings.t("failed"), fatal:true})
    }
  }

  component Label: Text {
    color: root.ink
    font.family: Style.font.menuFamily
    font.pixelSize: Style.font.body
    textFormat: Text.PlainText
    elide: Text.ElideRight
    verticalAlignment: Text.AlignVCenter
  }

  component Control: Label {
    horizontalAlignment: Text.AlignHCenter
    height: root.rowHeight
    color: controlMouse.containsMouse ? root.accent : root.ink
    signal clicked()
    MouseArea {
      id: controlMouse
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onClicked: parent.clicked()
    }
  }

  OverlayWindow {
    id: panel
    shown: root.opened && !root.recording
    WlrLayershell.namespace: "omarchy-menu"

    Rectangle { anchors.fill: parent; color: Commons.Color.menu.scrim }
    MouseArea { anchors.fill: parent; onClicked: root.dismiss() }

    Item {
      id: commands
      Keys.onPressed: function(event) {
        const ctrl = event.modifiers & Qt.ControlModifier
        const key = event.key
        const enter = key === Qt.Key_Return || key === Qt.Key_Enter
        if (key === Qt.Key_Escape) {
          if (!root.busy && !root.editing && field.text) field.clear()
          else root.back()
        } else if (root.busy) {
          if (root.page.title || enter) event.accepted = true
          return
        } else if (enter && ctrl && root.page.run) root.send("run")
        else if (enter && !(root.multiline && (event.modifiers & Qt.ShiftModifier))) root.accept()
        else if (ctrl && key === Qt.Key_K) root.send("tools")
        else if (ctrl && key === Qt.Key_S && root.page.save) root.send("save")
        else if (ctrl && key === Qt.Key_C && root.page.copy && !field.selectedText) root.send("copy")
        else if (ctrl && key === Qt.Key_O && root.page.browse) root.send("browse")
        else if (key === Qt.Key_Tab && root.editing && root.rows.length) root.alternate = !root.alternate
        else if (key === Qt.Key_Tab && root.current.toggle) root.send(root.current.toggle)
        else if (root.timing && key === Qt.Key_R) root.resetClock()
        else if (!root.editing && root.rows.length && (key === Qt.Key_Down || key === Qt.Key_Up))
          list.currentIndex = (list.currentIndex + (key === Qt.Key_Down ? 1 : -1) + root.rows.length) % root.rows.length
        else { root.alternate = false; return }
        event.accepted = true
      }
    }

    BorderSurface {
      id: card
      width: Math.min(Style.space(456), panel.width - Style.gapsOut * 2)
      height: column.implicitHeight + contentTopInset + contentBottomInset
      anchors.horizontalCenter: parent.horizontalCenter
      y: Math.max(Style.gapsOut, Math.round((panel.height - Math.max(height, column.unfiltered)) / 2))
      radius: Style.cornerRadius
      color: Commons.Color.menu.background
      borderSpec: Border.surfaceSpec("menu", "border", Commons.Color.menu.border, Math.max(1, Style.space(2)))
      padding: Style.spacing.panelPadding
      MouseArea { anchors.fill: parent }

      Column {
        id: column
        x: card.contentLeftInset
        y: card.contentTopInset
        width: card.width - card.contentLeftInset - card.contentRightInset
        spacing: Style.spacing.md
        readonly property real above: header.height + (picture.visible ? picture.height + spacing : 0)
          + (body.visible ? body.height + spacing : 0) + (errorLine.visible ? errorLine.height + spacing : 0)
          + (entry.visible ? entry.height + spacing : 0) + footer.height + 2 * spacing
        readonly property int capacity: Math.max(1, Math.min(7, Math.floor((root.available - above) / root.rowHeight)))
        readonly property real unfiltered: above + Math.min(capacity, (root.page.rows || []).length) * root.rowHeight
          + card.contentTopInset + card.contentBottomInset

        Item {
          id: header
          width: parent.width
          height: root.rowHeight
          Control {
            id: arrow
            width: height
            text: root.page.back ? (Commons.I18n.rightToLeft ? "" : "") : ""
            Image {
              anchors.centerIn: parent
              visible: !root.page.back
              width: Math.round(root.rowHeight * 0.66)
              height: width
              sourceSize: Qt.size(width * 2, height * 2)
              source: Qt.resolvedUrl("toolbox.svg")
              fillMode: Image.PreserveAspectFit
            }
            font.pixelSize: Style.font.title
            onClicked: root.page.back ? root.back() : root.send("tools")
          }
          Label {
            anchors.left: arrow.right
            anchors.right: context.left
            anchors.rightMargin: root.pad
            height: parent.height
            font.pixelSize: Style.font.heading
            font.bold: true
            text: root.page.title || "Toolbox"
          }
          Label {
            id: context
            anchors.right: parent.right
            anchors.rightMargin: root.pad
            height: parent.height
            width: Math.min(implicitWidth, parent.width * 0.43)
            opacity: 0.7
            font.pixelSize: Style.font.bodySmall
            elide: Text.ElideMiddle
            text: root.busy ? strings.t("loading") : root.page.context || root.page.size || ""
          }
        }

        Image {
          id: picture
          visible: !!root.page.image
          width: parent.width
          height: Math.max(1, Math.min(Style.space(196), root.available * 0.26))
          source: root.page.image || ""
          fillMode: Image.PreserveAspectFit
          asynchronous: true
          cache: false
          Rectangle {
            readonly property var region: root.page.selection || []
            readonly property var pixels: root.page.pixels || [1,1]
            visible: !drag.pressed && region.length === 4
            x: drag.x + (region[0] || 0) * drag.width / pixels[0]
            y: drag.y + (region[1] || 0) * drag.height / pixels[1]
            width: Math.max(0, Math.min((region[2] || 0) * drag.width / pixels[0], drag.x + drag.width - x))
            height: Math.max(0, Math.min((region[3] || 0) * drag.height / pixels[1], drag.y + drag.height - y))
            border.color: root.accent
            color: "transparent"
          }
          Rectangle {
            visible: drag.pressed
            x: drag.x + Math.min(drag.x0,drag.x1)
            y: drag.y + Math.min(drag.y0,drag.y1)
            width: Math.abs(drag.x1-drag.x0)
            height: Math.abs(drag.y1-drag.y0)
            border.color: root.accent
            color: "transparent"
          }
          MouseArea {
            id: drag
            anchors.centerIn: parent
            width: picture.paintedWidth
            height: picture.paintedHeight
            enabled: !!root.page.crop && picture.status === Image.Ready
            cursorShape: Qt.CrossCursor
            property real x0
            property real y0
            property real x1
            property real y1
            onPressed: function(mouse) { x0 = x1 = mouse.x; y0 = y1 = mouse.y }
            onPositionChanged: function(mouse) {
              x1 = Math.min(width, Math.max(0, mouse.x))
              y1 = Math.min(height, Math.max(0, mouse.y))
            }
            onReleased: {
              const sx = root.page.pixels[0] / width, sy = root.page.pixels[1] / height
              if (Math.abs(x1-x0) < 2 || Math.abs(y1-y0) < 2) return
              root.send("region", [Math.min(x0,x1)*sx, Math.min(y0,y1)*sy,
                Math.abs(x1-x0)*sx, Math.abs(y1-y0)*sy].map(Math.round).join(" "))
            }
          }
        }

        Flickable {
          id: body
          visible: !!root.page.body
          width: parent.width
          height: Math.min(contentHeight, root.available * 0.22)
          contentHeight: result.implicitHeight + Style.spacing.md
          clip: true
          boundsBehavior: Flickable.StopAtBounds
          Label {
            id: result
            textFormat: root.page.styled ? Text.StyledText : Text.PlainText
            x: root.pad
            width: parent.width - 2 * root.pad
            wrapMode: Text.Wrap
            elide: Text.ElideNone
            text: root.page.body || ""
          }
        }

        Label {
          id: errorLine
          visible: !!text
          width: parent.width
          leftPadding: root.pad
          wrapMode: Text.Wrap
          maximumLineCount: 3
          text: root.page.error || ""
          color: root.accent
        }


        Item {
          id: entry
          width: parent.width
          visible: !root.page.fatal
          height: root.multiline ? Math.min(root.available * 0.22, Math.max(root.rowHeight * 2, editor.contentHeight + root.pad * 2)) : root.rowHeight
          Rectangle {
            anchors.fill: parent
            color: root.ink
            opacity: 0.055
            radius: Math.min(Style.cornerRadius, Style.space(9))
          }
          Label {
            x: root.pad
            height: root.rowHeight
            width: parent.width - 2 * root.pad
            text: root.timing ? root.clockText() : root.page.prompt || strings.t("search")
            visible: root.timing || !(root.multiline ? editor.text : field.text)
            horizontalAlignment: root.timing ? Text.AlignHCenter : Text.AlignLeft
            opacity: root.timing ? 1 : 0.6
            font.pixelSize: root.timing ? Style.font.title : Style.font.body
          }
          TextInput {
            id: field
            anchors.fill: parent
            leftPadding: root.pad
            rightPadding: root.pad
            focus: true
            clip: true
            selectByMouse: true
            readOnly: root.timing
            visible: !root.multiline
            color: root.ink
            font.family: Style.font.menuFamily
            font.pixelSize: Style.font.body
            verticalAlignment: TextInput.AlignVCenter
            echoMode: root.page.mode === "password" || !root.page.title ? TextInput.Password : TextInput.Normal
            passwordMaskDelay: 0
            Keys.forwardTo: [commands]
            onTextChanged: if (!root.editing && !root.busy) root.filter()
          }
          Flickable {
            id: scroll
            visible: root.multiline
            anchors.fill: parent
            anchors.margins: root.pad
            clip: true
            contentHeight: editor.contentHeight
            boundsBehavior: Flickable.StopAtBounds
            TextEdit {
              id: editor
              width: scroll.width
              height: Math.max(scroll.height, contentHeight)
              color: root.ink
              font.family: Style.font.menuFamily
              font.pixelSize: Style.font.body
              selectByMouse: true
              textFormat: TextEdit.PlainText
              wrapMode: TextEdit.Wrap
              Keys.forwardTo: [commands]
              onCursorRectangleChanged: {
                if (cursorRectangle.y < scroll.contentY) scroll.contentY = cursorRectangle.y
                else if (cursorRectangle.y + cursorRectangle.height > scroll.contentY + scroll.height)
                  scroll.contentY = cursorRectangle.y + cursorRectangle.height - scroll.height
              }
            }
          }
          Label {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: Style.spacing.lg
            x: root.pad
            width: parent.width - 2 * root.pad
            visible: root.multiline && !editor.text
            text: (root.page.example || "").replace(/\s+/g, " ")
            font.pixelSize: Style.font.bodySmall
            opacity: 0.52
          }
        }

        ListView {
          id: list
          width: parent.width
          visible: height > 0
          height: Math.min(root.rows.length, column.capacity) * root.rowHeight
          clip: true
          model: root.rows
          boundsBehavior: Flickable.StopAtBounds
          highlightMoveDuration: 0
          highlightResizeDuration: 0
          delegate: Rectangle {
            id: row
            required property var modelData
            required property int index
            readonly property bool selected: (!root.editing || root.alternate) && ListView.isCurrentItem
            width: list.width
            height: root.rowHeight
            radius: Math.min(Style.cornerRadius, Style.space(9))
            color: selected ? Commons.Color.menu.selectedBackground : "transparent"
            border.width: mouse.containsMouse && !selected ? 1 : 0
            border.color: Commons.Color.menu.selectedBackground
            Label {
              id: icon
              height: parent.height
              width: root.rowHeight
              horizontalAlignment: Text.AlignHCenter
              color: row.selected ? root.accent : root.ink
              text: row.modelData.icon
            }
            Label {
              anchors.left: icon.right
              anchors.right: detail.left
              anchors.rightMargin: root.pad
              height: parent.height
              color: row.selected ? root.accent : root.ink
              text: row.modelData.name
            }
            Label {
              id: detail
              anchors.right: parent.right
              anchors.rightMargin: root.pad
              height: parent.height
              width: Math.min(implicitWidth, parent.width * 0.46)
              opacity: 0.75
              font.pixelSize: Style.font.bodySmall
              text: row.modelData.detail
            }
            MouseArea {
              id: mouse
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onClicked: function(event) {
                root.send(event.modifiers & Qt.ControlModifier && row.modelData.toggle ? row.modelData.toggle : row.modelData.id)
              }
            }
          }
        }

        Item {
          id: footer
          width: parent.width
          height: root.rowHeight
          Control {
            id: cancel
            width: implicitWidth + 2 * root.pad
            text: "Esc  " + strings.t(root.busy ? "cancel" : root.page.back ? "back" : "hide")
            opacity: 0.75
            font.pixelSize: Style.font.bodySmall
            onClicked: root.back()
          }
          Control {
            anchors.left: cancel.right
            anchors.right: next.left
            opacity: 0.7
            font.pixelSize: Style.font.bodySmall
            text: root.timing ? strings.t("reset") : root.current.toggle ? strings.t("select")
              : root.page.crop ? strings.t("crop") : root.multiline ? strings.t("newline")
              : list.count > column.capacity ? (list.currentIndex + 1) + " / " + list.count : root.page.size || ""
            onClicked: {
              if (root.timing) root.resetClock()
              else if (root.current.toggle) root.send(root.current.toggle)
              else if (root.multiline) editor.insert(editor.cursorPosition,"\n")
            }
          }
          Control {
            id: next
            anchors.right: parent.right
            width: Math.min(implicitWidth + 2 * root.pad, parent.width * 0.42)
            visible: !root.busy && !root.page.fatal
            font.pixelSize: Style.font.bodySmall
            font.bold: true
            text: root.timing ? strings.t(root.paused ? "resume" : "pause")
              : !root.editing && !root.current.id && !root.page.browser ? strings.t("empty")
              : (root.page.mode === "edit" && root.page.pixels ? strings.t("resize") : strings.t("submit")) + "  ↵"
            onClicked: root.accept()
          }
        }
      }
    }
  }
}
