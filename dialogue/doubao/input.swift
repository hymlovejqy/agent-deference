import Cocoa
import ApplicationServices
let pid=pid_t(CommandLine.arguments[1])!
let app=AXUIElementCreateApplication(pid)
func okay()->Bool {
    if NSWorkspace.shared.frontmostApplication?.processIdentifier != pid || NSWorkspace.shared.frontmostApplication?.bundleIdentifier != "com.bot.pc.doubao"{return false}
    var f:CFTypeRef?;var r:CFTypeRef?
    guard AXUIElementCopyAttributeValue(app,"AXFocusedUIElement" as CFString,&f) == .success else {return false}
    AXUIElementCopyAttributeValue(f as! AXUIElement,"AXRole" as CFString,&r)
    return (r as? String)=="AXTextArea"
}
guard okay() else {exit(3)}
func key(_ code:CGKeyCode,_ flags:CGEventFlags) {
    guard okay() else {exit(5)}
    for down in [true,false] {
        let e=CGEvent(keyboardEventSource:nil,virtualKey:code,keyDown:down)!
        e.flags=flags
        e.postToPid(pid)
        usleep(40000)
    }
}
if CommandLine.arguments[2]=="send"{key(36,[]);exit(0)}
let msg=String(data:FileHandle.standardInput.readDataToEndOfFile(),encoding:.utf8)!
guard msg.count>50 && msg.count<2500 else {exit(11)}
let pb=NSPasteboard.general
let original = (pb.pasteboardItems ?? []).map { old -> NSPasteboardItem in
    let copy = NSPasteboardItem()
    for t in old.types {if let data=old.data(forType:t){copy.setData(data,forType:t)}}
    return copy
}
guard okay() else {exit(4)}
pb.clearContents()
pb.setString(msg,forType:.string)
let version=pb.changeCount
if okay(){key(9,.maskCommand)}
usleep(270000)
if pb.changeCount==version {pb.clearContents();if !original.isEmpty{pb.writeObjects(original)}}
