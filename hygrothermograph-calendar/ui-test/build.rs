use std::env;
use std::fs;
use std::path::PathBuf;

const BUFFER_LEN: usize = (176 / 8) * 264;
const FRAME_FILES: &[&str] = &[
    "01_home_rain.bin",
    "02_home_clear.bin",
    "03_calendar.bin",
    "04_forecast.bin",
    "05_wifi.bin",
];

fn main() {
    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").expect("CARGO_MANIFEST_DIR"));
    let frames_dir = manifest_dir.join("frames");
    let out_dir = PathBuf::from(env::var("OUT_DIR").expect("OUT_DIR"));

    println!("cargo::rerun-if-changed=frames");

    for name in FRAME_FILES {
        println!("cargo::rerun-if-changed=frames/{name}");
        let src = frames_dir.join(name);
        let dst = out_dir.join(name);
        if src.exists() {
            fs::copy(&src, &dst).expect("copy generated UI frame");
        } else {
            fs::write(&dst, [0xFFu8; BUFFER_LEN]).expect("write placeholder UI frame");
        }
    }
}
