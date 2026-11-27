# Apple Frameworks (SDK 27) High-Level API Skill

Prefer Apple's highest-level declarative APIs over manual plumbing.

- **FoundationModels (On-Device LLM)**: Check `SystemLanguageModel.default.availability` (`case .available:`). Create `LanguageModelSession(instructions:)` and use `@Generable` structs for typed structured output (`session.respond(to: prompt, generating: MyType.self)`), handling `LanguageModelSession.GenerationError.exceededContextWindowSize`.
- **Swift Concurrency (Swift 6.2)**: Adopt approachable concurrency defaults; isolate UI state with `@MainActor`, mark pure non-UI async helpers `nonisolated` or offload heavy CPU work explicitly to background executors instead of unchecked `@unchecked Sendable` hacks.
- **Swift Stdlib (`InlineArray` & `Span`)**: Use `InlineArray<N, T>` for fixed-size stack/inline buffers (`~Copyable` compatible) and `Span<T>` for safe zero-copy contiguous memory views instead of unsafe raw pointer arithmetic.
- **SwiftData Class Inheritance**: Model polymorphic hierarchies (`@Model class Trip` -> `@Model class BusinessTrip: Trip`) and query subclasses directly or filter with `#Predicate { $0 is BusinessTrip }`.
- **Swift Charts 3D**: `Chart3D { ... }` + `SurfacePlot(x:y:z:)` with `.chart3DPose(...)` and `.chart3DCameraProjection(...)`.
- **AppIntents & Visual Intelligence**: Use `@ComputedProperty`, `supportedModes` (foreground/background), and `IntentValueQuery` + `SemanticContentDescriptor` (`AppEntity` / `DisplayRepresentation`) for visual search integration.
- **StoreKit**: Use `SubscriptionOfferView` and `.subscriptionStatusTask(for:)` with `Transaction.currentEntitlements(for:)` and `AppTransaction` instead of legacy receipt validation.
- **MapKit + GeoToolbox**: Use `PlaceDescriptor` and `PlaceRepresentation` to convert cleanly between addresses, coordinates, and `MKMapItem`.
- **WidgetKit & visionOS / AssistiveAccess**: Respect `widgetRenderingMode` (`.fullColor`, `.accented`), `.widgetAccentable(_:)`, `levelOfDetail`, `showsWidgetContainerBackground`, visionOS `WidgetMountingStyle` (elevated/recessed), and `AssistiveAccess` scenes (`#Preview(traits: .assistiveAccess)`).
- **Foundation `AttributedString`**: Use native paragraph `TextAlignment`, writing direction, line height, and `DiscontiguousAttributedSubstring` APIs.
