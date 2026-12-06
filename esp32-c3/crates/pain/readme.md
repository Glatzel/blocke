# pain

Shared `no_std` panic handler crate for `esp32-c3` binaries.

- **Debug builds (`cfg(debug_assertions)`):** Uses `esp-backtrace` for panic diagnostics over `defmt`.
- **Release builds (`cfg(not(debug_assertions))`):** Uses `panic-halt` for minimal binary size.
