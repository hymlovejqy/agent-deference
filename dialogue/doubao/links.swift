import Cocoa
import ApplicationServices
let args=Array(CommandLine.arguments.dropFirst())
let p=pid_t(args.first!)!
let app=AXUIElementCreateApplication(p)
func attr(_ elem: AXUIElement, _ key:String)->CFTypeRef? {
    var result:CFTypeRef?
    if AXUIElementCopyAttributeValue(elem, key as CFString, &result) == .success {return result}
    return nil
}
func children(_ e:AXUIElement)->[AXUIElement] {return attr(e,"AXChildren") as? [AXUIElement] ?? []}
func str(_ e:AXUIElement,_ k:String)->String {return attr(e,k) as? String ?? ""}
func info(_ e:AXUIElement)->[String:Any]{
    var meta:[String:Any]=[:]
    for key in ["AXRole","AXTitle","AXDescription","AXIdentifier","AXHelp","AXPlaceholderValue","AXValue","AXDOMIdentifier","AXSubrole"] {
        let s=str(e,key)
        if s != "" {meta[String(key.dropFirst(2))]=s}
    }
    if let url=attr(e,"AXURL") as? URL {meta["URLpath"]=url.path}
    if let selected=attr(e,"AXSelected") as? Bool {meta["Selected"]=selected}
    var pos=CGPoint.zero
    var size=CGSize.zero
    if let v=attr(e,"AXPosition"){AXValueGetValue(v as! AXValue,.cgPoint,&pos)}
    if let v=attr(e,"AXSize"){AXValueGetValue(v as! AXValue,.cgSize,&size)}
    meta["rect"]=[Int(pos.x),Int(pos.y),Int(size.width),Int(size.height)]
    return meta
}
func printjson(_ obj:Any){
    print(String(data:try! JSONSerialization.data(withJSONObject:obj,options:[]),encoding:.utf8)!)
}
func element(_ path:String)->AXUIElement {
    var e=app
    for idx in path.split(separator:".").map({Int($0)!}){
        let ls=children(e);if idx>=ls.count{exit(2)};e=ls[idx]
    }
    return e
}
var count=0
func walk(_ e:AXUIElement,_ path:String,_ depth:Int) {
    count+=1
    if count>2500{return}
    let ls=children(e)
    var desc=info(e)
    desc["path"]=path;desc["children"]=ls.count
    printjson(desc)
    if depth>0{for (idx,c) in ls.enumerated(){walk(c,path=="" ? String(idx):path+"."+String(idx),depth-1)}}
}
switch args[1]{
case "dump":walk(element(args.count>3 ? args[3]:""),args.count>3 ? args[3]:"",Int(args[2])!)
case "press":
    let e=element(args[2])
    if ![str(e,"AXTitle"),str(e,"AXDescription"),str(e,"AXHelp"),str(e,"AXIdentifier"),str(e,"AXValue")].contains(args[3]){exit(3)}
    print(AXUIElementPerformAction(e,kAXPressAction as CFString).rawValue)
case "enhance": print(AXUIElementSetAttributeValue(app,"AXEnhancedUserInterface" as CFString,kCFBooleanTrue).rawValue)
case "actions":
    var list:CFArray?; AXUIElementCopyActionNames(element(args[2]),&list)
    print(list ?? [] as CFArray)
default:exit(1)
}
