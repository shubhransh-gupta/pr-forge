# SwiftUI 27 (Xcode 27 / SDK 27.0) Skill

Authoritative rules for iOS 27+ (and aligned macOS/watchOS/tvOS/visionOS 27) SwiftUI code.

## 1. `@State` is Now a Macro (Critical Compile Rules)
- If `init` assigns to a `@State` property, **omit** the inline `= defaultValue` on the `@State` declaration (otherwise Swift 27 fails with `variable 'self.x' used before being initialized`, or `body` reads the inline default instead of `init`'s value).
- Never stack composed property wrappers on `@State` (causes `invalid redeclaration of synthesized property`).
- Types with `@State` + private stored properties no longer synthesize a private memberwise `init`; write an explicit `init` when extensions call `self.init(...)`.

## 2. `@ContentBuilder` Unification
- SwiftUI 27 unifies result builders under `@ContentBuilder`.
- If `.overlay` or `.background` hits ambiguous `ShapeStyle` overloads, disambiguate explicitly (e.g. `Color.clear` or explicit `ShapeStyle`).
- Avoid deeply branching `if/else` trees inside `Chart`/`View` builders; extract small subviews or use `ForEach`.

## 3. Drag-to-Reorder in Any Container (Not Just `List`)
- Attach `.reorderable()` on `ForEach` inside `ScrollView`, `LazyVGrid`, `LazyVStack`, or custom `Layout`, and `.reorderContainer(for: Item.self) { difference in ... }` on the parent container (`ReorderDifference` provides `.sources` and `.destination.position` = `.before(id)` or `.end`). Unavailable on tvOS.

## 4. Swipe Actions Outside `List`
- Wrap `ScrollView` + `LazyVStack`/`LazyVGrid` with `.swipeActionsContainer()` and attach `.swipeActions(edge:allowsFullSwipe:content:)` (optionally `onPresentationChanged: { isPresented in ... }`) to rows. Unavailable on tvOS.

## 5. Item-Driven Alerts & Confirmation Dialogs
- Use `.alert("Title", item: $optionalItem) { item in ... } message: { item in ... }` and `.confirmationDialog("Title", item: $optionalItem) { item in ... }`, mirroring `.sheet(item:)`.

## 6. Toolbars & Search (SDK 27 + Liquid Glass)
- Control overflow with `.visibilityPriority(.high)`, `ToolbarOverflowMenu { ... }`, `.toolbar(id:)` customizable toolbars, `.toolbarMinimizeBehavior(...)`, `.topBarPinnedTrailing` placement, `.contentMarginsRemoved()`, `ToolbarPlacement.statusBar`, and dynamic `ForEach`/`EmptyView` directly inside `.toolbar { ... }`.
- Pair search with `.searchable(...)`, `.navigationSubtitle(_:)`, and `.matchedTransitionSource(id:in:)`.

## 7. `AsyncImage`, `WebView`, Styled Text, Liquid Glass, `AlarmKit`
- **AsyncImage**: Standard HTTP caching is default; use `AsyncImage(request: URLRequest(url: u, cachePolicy: .returnCacheDataElseLoad))` or `.asyncImageURLSession(customSession)`.
- **Liquid Glass**: Apply `.glassEffect()` or `.glassEffect(in: .rect(cornerRadius: 16))` (interactive glass for controls); group sibling glass elements in `GlassEffectContainer(spacing:) { ... }` with `.glassEffectID(_:in:)` / `.glassEffectUnion(id:namespace:)` for morphing.
- **Native WebKit**: `import WebKit`; embed `WebView(url:)` or `WebView(page)` driven by observable `WebPage` (`findNavigator(isPresented:)` for find-in-page).
- **Rich Text**: `TextEditor(text: $attributedString)` supports native `AttributedString` styling.
- **AlarmKit**: Check `AlarmManager.shared.authorizationState` (`NSAlarmKitUsageDescription` in `Info.plist`) and observe `alarmUpdates` for alarms & countdown timers.
