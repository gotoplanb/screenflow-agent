// Opens a copy of a project's document with ScreenFlow's own data model, edits it the way a
// person would, saves, and opens it again. Prints "ok" if everything held.
import AppKit
import CoreData

// Without this, AppKit isn't loaded and titles' colours and fonts can't be decoded.
_ = [NSColor.self, NSFont.self, NSParagraphStyle.self] as [AnyClass]

let copy = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".dat")
try FileManager.default.copyItem(at: URL(fileURLWithPath: CommandLine.arguments[1]), to: copy)
defer { try? FileManager.default.removeItem(at: copy) }
let place = "/Applications/ScreenFlow.app/Contents/Resources/Scarlett.momd/Scarlett10.mom"
let model = NSManagedObjectModel(contentsOf: URL(fileURLWithPath: place))!.mutableCopy() as! NSManagedObjectModel
for entity in model.entities { entity.managedObjectClassName = "NSManagedObject" }

func open() throws -> NSManagedObjectContext {
    let store = NSPersistentStoreCoordinator(managedObjectModel: model)
    try store.addPersistentStore(ofType: NSBinaryStoreType, configurationName: nil, at: copy,
                                 options: [NSBinaryStoreInsecureDecodingCompatibilityOption: true])
    let context = NSManagedObjectContext(concurrencyType: .mainQueueConcurrencyType)
    context.persistentStoreCoordinator = store
    return context
}
func all(_ name: String, _ context: NSManagedObjectContext) throws -> [NSManagedObject] {
    let ask = NSFetchRequest<NSManagedObject>()
    ask.entity = model.entitiesByName[name]!
    return try context.fetch(ask)
}
func start(_ clip: NSManagedObject) -> Int { clip.value(forKey: "startTime") as! Int }

let first = try open()
let clips = try all("MediaClip", first)
let wanted = clips.map { start($0) + 100 }.sorted()
for clip in clips { clip.setValue(start(clip) + 100, forKey: "startTime") }
let properties = try all("DocumentProperties", first)[0]
let names = (properties.value(forKey: "propertyDictionary") as! NSDictionary).mutableCopy() as! NSMutableDictionary
names["documentSaveCounter"] = 2
properties.setValue(names, forKey: "propertyDictionary")
let track = NSEntityDescription.insertNewObject(forEntityName: "Track", into: first)
track.setValue(9, forKey: "zorder")
try first.save()
first.delete(track)
try first.save()

let second = try open()
let kept = try all("MediaClip", second)
guard kept.map(start).sorted() == wanted else { fatalError("clips moved to the wrong place") }
guard kept.allSatisfy({ $0.value(forKey: "source") != nil }) else { fatalError("a clip lost its file") }
second.delete(kept[0])
try second.save()
let left = try all("MediaClip", try open()).count
guard left == kept.count - 1 else { fatalError("deleting a clip didn't hold") }
print("ok")
