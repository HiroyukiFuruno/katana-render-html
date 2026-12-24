use std::{env, fs, io::Write};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args_os().skip(1);
    let Some(input) = args.next() else {
        return Err("pass the DOM bootstrap source path".into());
    };
    let Some(path) = args.next() else {
        return Err("pass the output cache path".into());
    };
    if args.next().is_some() {
        return Err("unexpected arguments".into());
    }
    let source = fs::read_to_string(input)?;
    v8::V8::set_flags_from_string("--single-threaded");
    v8::V8::initialize_platform(v8::new_single_threaded_default_platform(false).make_shared());
    v8::V8::initialize();
    let isolate = &mut v8::Isolate::new(Default::default());
    v8::scope!(let hs, isolate);
    let context = v8::Context::new(hs, Default::default());
    let scope = &mut v8::ContextScope::new(hs, context);
    let text = v8::String::new(scope, &source).ok_or("DOM source allocation failed")?;
    let name =
        v8::String::new(scope, "krr-html-dom-bootstrap").ok_or("origin allocation failed")?;
    let origin = v8::ScriptOrigin::new(
        scope,
        name.into(),
        0,
        0,
        false,
        0,
        Some(name.into()),
        false,
        false,
        false,
        None,
    );
    let mut input = v8::script_compiler::Source::new(text, Some(&origin));
    let script = v8::script_compiler::compile(
        scope,
        &mut input,
        // 開くたびに未使用のDOM関数まで復元すると、再表示時の常駐メモリが増える。
        v8::script_compiler::CompileOptions::NoCompileOptions,
        v8::script_compiler::NoCacheReason::NoReason,
    )
    .ok_or("DOM bootstrap compilation failed")?;
    let cache = script
        .get_unbound_script(scope)
        .create_code_cache()
        .ok_or("DOM code cache generation failed")?;
    let mut output = v8::script_compiler::cached_data_version_tag()
        .to_le_bytes()
        .to_vec();
    output.extend_from_slice(&cache);
    fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(path)?
        .write_all(&output)?;
    println!(
        "versionTag={} cacheBytes={}",
        v8::script_compiler::cached_data_version_tag(),
        cache.len()
    );
    Ok(())
}
