import ApplicationServices
import Cocoa
let a=Array(CommandLine.arguments.dropFirst())
let pid=pid_t(a[0])!
guard let app=NSWorkspace.shared.frontmostApplication,app.processIdentifier==pid && app.bundleIdentifier=="com.bot.pc.doubao" else {exit(4)}
let pos=CGPoint(x:Double(a[1])!,y:Double(a[2])!)
var el:AXUIElement?
if AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(),Float(pos.x),Float(pos.y),&el) != .success {exit(5)}
var ep:pid_t=0; AXUIElementGetPid(el!,&ep)
let bundle=NSRunningApplication(processIdentifier:ep)?.bundleIdentifier ?? "none"
guard ep==pid || bundle.hasPrefix("com.bot.pc.doubao.") else {print("Not Doubao");exit(6)}
let source=CGEventSource(stateID:.hidSystemState)
let types:[CGEventType] = a.count>3 ? [.mouseMoved]:[.mouseMoved,.leftMouseDown,.leftMouseUp]
for type in types {
    let e=CGEvent(mouseEventSource:source,mouseType:type,mouseCursorPosition:pos,mouseButton:.left)!
    e.setIntegerValueField(.mouseEventClickState,value:1)
    e.post(tap:.cghidEventTap);usleep(38000)
}
