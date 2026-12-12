use anyhow::Context;
use std::{env, os::unix::process::CommandExt, process::Command};
fn main() -> anyhow::Result<()> {
    let call = omarchy_toolbox::parse(env::args_os().skip(1), env::var_os("FOLIO_TARGET"))?;
    let exe = env::current_exe()?;
    let root = exe
        .parent()
        .context("Toolbox installation directory missing")?;
    let err = Command::new(root.join(".venv/bin/python"))
        .arg("-I")
        .arg(root.join("launch.py"))
        .arg(call.action)
        .args(call.files)
        .exec();
    Err(err).context("cannot start Toolbox, run install.sh again")
}
