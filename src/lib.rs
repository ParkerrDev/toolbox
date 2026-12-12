//! Validate desktop entry points before crossing the process boundary.
use std::ffi::{OsStr, OsString};
use std::path::Path;

const CATALOG: &str = include_str!("../catalog.json");
const MAX_FILES: usize = 128;

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("unknown Toolbox action")]
    Action,
    #[error("select up to 128 local files or folders")]
    Selection,
    #[error("could not reserve memory for the selection")]
    Capacity,
}

#[derive(Debug)]
pub struct Launch {
    pub action: OsString,
    pub files: Vec<OsString>,
}

fn known(key: &str) -> bool {
    matches!(key, "choose" | "mcp" | "run" | "search")
        || (key.len() <= 80
            && CATALOG.lines().take(1024).any(|line| {
                line.strip_prefix("  \"")
                    .and_then(|s| s.split_once("\": "))
                    .is_some_and(|(id, _)| id == key)
            }))
}

/// Parse positional arguments, keeping filenames opaque and out of the shell.
///
/// # Errors
/// Rejects unknown actions, relative paths and oversized selections.
pub fn parse(
    mut args: impl Iterator<Item = OsString>,
    target: Option<OsString>,
) -> Result<Launch, Error> {
    let mut action = args.next().unwrap_or_else(|| OsString::from("choose"));
    if action == OsStr::new("folio") {
        action = target.unwrap_or_else(|| OsString::from("choose"));
    }
    if !action.to_str().is_some_and(known) {
        return Err(Error::Action);
    }
    let mut files = Vec::new();
    files
        .try_reserve_exact(MAX_FILES)
        .map_err(|_| Error::Capacity)?;
    for path in args.take(MAX_FILES.saturating_add(1)) {
        if files.len() == MAX_FILES || (action != "search" && !Path::new(&path).is_absolute()) {
            return Err(Error::Selection);
        }
        files.push(path);
    }
    Ok(Launch { action, files })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn dispatch() -> Result<(), Error> {
        let name = OsString::from("/tmp/-it's $ (a)\n");
        let call = parse(
            [OsString::from("folio"), name.clone()].into_iter(),
            Some("photo-editor".into()),
        )?;
        assert_eq!(call.files, [name]);
        assert_eq!(call.action, "photo-editor");
        assert!(parse(["fake".into()].into_iter(), None).is_err());
        assert!(parse(["choose".into(), "-c".into()].into_iter(), None).is_err());
        assert!(
            parse(
                std::iter::once("choose".into()).chain(std::iter::repeat(OsString::from("/x"))),
                None
            )
            .is_err()
        );
        Ok(())
    }
}
