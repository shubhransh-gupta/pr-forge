# UIKit Modernization & Liquid Glass (Xcode 27) Skill

## 1. Eliminate `UIScreen.main`
- **Scale**: Replace `UIScreen.main.scale` with `traitCollection.displayScale` inside views/VCs. If cached (e.g., layer contentsScale, offscreen renderer), register invalidation via `registerForTraitChanges([UITraitDisplayScale.self]) { ... }`.
- **Bounds**: Replace `UIScreen.main.bounds` with `view.bounds` (or `view.window?.windowScene?.screen.bounds` only when screen-level geometry is truly required).

## 2. Orientation & Adaptive Layout
- Do not inspect `UIDevice.current.orientation` or `interfaceOrientation` for layout decisions.
- Use `traitCollection.horizontalSizeClass` / `verticalSizeClass`, `view.bounds.size`, or `viewWillTransition(to:with:)` size parameter.

## 3. Safe Area & Margins
- Replace `topLayoutGuide` / `bottomLayoutGuide` and hardcoded status/nav bar heights with `view.safeAreaLayoutGuide` and `directionalLayoutMargins` (`NSDirectionalEdgeInsets`).
- Use `contentLayoutGuide` / `frameLayoutGuide` and `adjustedContentInset` on `UIScrollView`.

## 4. Scene Lifecycle
- Adopt `UISceneDelegate` (`UIWindowSceneDelegate`) + `UIApplicationSceneManifest` in `Info.plist` (or `application(_:configurationForConnecting:options:)`), moving window creation out of `AppDelegate`.

## 5. Liquid Glass in UIKit
- Use `UIVisualEffectView(effect: UIGlassEffect())` (configure `isInteractive`, `tintColor`, corner radius) and group multiple glass views inside `UIGlassContainerEffect` (`spacing`).
- Configure scroll edge interaction via `UIScrollEdgeElementContainerInteraction` / scroll edge effect styles rather than custom blur overlays.
