import Cocoa
let pid=pid_t(CommandLine.arguments[1])!
guard let a=NSRunningApplication(processIdentifier:pid),a.bundleIdentifier=="com.bot.pc.doubao" else {exit(2)}
if !a.isActive {a.activate(options:[])}
for _ in 0..<20 {
    Thread.sleep(forTimeInterval:0.05)
    if NSWorkspace.shared.frontmostApplication?.processIdentifier==pid {exit(0)}
}
exit(4)
