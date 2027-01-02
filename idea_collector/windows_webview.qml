import QtQuick
import QtWebView

Item {
    id: root
    property string dashboard: ""
    property string caption: page.title
    property string themeName: ""
    signal ready(string language)

    WebView {
        id: page
        anchors.fill: parent
        url: root.dashboard
        settings.localStorageEnabled: true
        settings.javaScriptEnabled: true
        settings.allowFileAccess: false
        onLoadingChanged: function(request) {
            if (request.status === WebView.LoadSucceededStatus) {
                syncTheme()
                runJavaScript("document.documentElement.lang", function(language) {
                    root.ready(String(language || "").replace(/"/g, ""))
                })
            } else if (request.status === WebView.LoadFailedStatus) {
                root.ready("")
            }
        }
        function syncTheme() {
            if (!root.dashboard || !url.toString().startsWith(root.dashboard))
                return
            runJavaScript("document.documentElement.classList.add('desktop-window'); document.documentElement.dataset.theme",
                function(name) {
                    if (typeof name === "string")
                        root.themeName = name.replace(/"/g, "")
                })
        }
        Timer {
            interval: 800
            repeat: true
            running: page.visible && !page.loading
            onTriggered: page.syncTheme()
        }
    }
}
