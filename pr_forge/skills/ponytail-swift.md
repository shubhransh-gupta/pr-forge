# Ponytail Swift Optimization Rules ("Ladder of Laziness")

Write minimal, senior-level Swift: 1 expressive line beats 10 lines of imperative boilerplate.

## 1. Ladder of Laziness (Ask Before Writing Any Line)
1. **Delete / Reuse**: Does an Apple framework or existing repo type already do this? Use it directly.
2. **Standard Library / Higher-Order First**: Never write a manual `for` loop with a mutable accumulator when `map`, `compactMap`, `flatMap`, `filter`, `reduce`, `first(where:)`, `allSatisfy`, `contains(where:)`, `Dictionary(grouping:by:)`, `Dictionary(uniqueKeysWithValues:)`, `zip`, or `sorted(using: KeyPathComparator(...))` solves it in one expression.
3. **Zero Unnecessary Wrappers**: Do not invent `BaseViewModel`, `NetworkManagerProtocolImpl`, or single-use helper structs unless polymorphism or testing explicitly requires them.
4. **Value Types & Declarative State**: Prefer `struct`, `@Observable`, `Codable`, and `Sendable` over `ObservableObject` + `@Published` + manual `CodingKeys`/boilerplate.

## 2. 10-Lines-to-1-Line Swift Replacements
- **Group & index**: `Dictionary(grouping: items, by: \.category)` instead of loop + `dict[key, default: []].append(item)`.
- **Filter + transform**: `items.compactMap(\.validURL)` or `items.compactMap { $0.isActive ? $0.title : nil }` instead of `var out = []; for ... { if ... { out.append(...) } }`.
- **Multi-key sort**: `items.sorted(using: [KeyPathComparator(\.priority, order: .reverse), KeyPathComparator(\.title)])`.
- **Async fan-out**: `async let a = fetchA(); async let b = fetchB(); return try await (a, b)` or `withThrowingTaskGroup` instead of serial awaits or completion callbacks.
- **Networking + JSON**: `try JSONDecoder().decode(T.self, from: try await URLSession.shared.data(from: url).0)` instead of custom request builders when simple GET suffices.
- **Lazy pipelines**: Insert `.lazy` before chained `.map/.filter` on large collections to avoid intermediate allocations.
- **Formatted output**: Use `.formatted(.currency(code: "USD"))` / `.formatted(.dateTime.month().day())` instead of creating `DateFormatter` / `NumberFormatter`.
- **SwiftUI bindings**: Pass `$model.property` or `\.keyPath` directly instead of duplicating state mirrors.
