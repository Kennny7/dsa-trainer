#[tauri::command]
fn get_application_version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![get_application_version])
        .run(tauri::generate_context!())
        .expect("error while running DSA Trainer Tauri application");
}
