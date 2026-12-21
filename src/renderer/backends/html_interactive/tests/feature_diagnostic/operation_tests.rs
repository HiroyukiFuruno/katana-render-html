use super::contract::{CatalogOperation, CatalogViewport};
use super::operation::validate_operation_inventory;
use super::operation_fixtures::all_toc_operation;
use super::resources::resource_state_matches_fixture;

fn decoration_operation(state: &str, target_selector: &str) -> CatalogOperation {
    CatalogOperation {
        schema: "krr-html84-operation-v1".to_owned(),
        condition_id: format!("decoration/{state}/1280x900@1"),
        case_id: "decoration".to_owned(),
        boundary_state: state.to_owned(),
        operation_kind: "load-and-observe-target".to_owned(),
        target_selector: Some(target_selector.to_owned()),
        viewport: CatalogViewport {
            width: 1280,
            height: 900,
            scale: 1.0,
        },
    }
}

#[test]
fn resource_settlement_requires_exact_fixture_state_before_and_after() {
    let expected = serde_json::json!({"state":"loaded","fonts":"ready"});
    assert!(resource_state_matches_fixture(
        &expected, &expected, &expected
    ));
    assert!(!resource_state_matches_fixture(
        &serde_json::json!({"state":"waiting","fonts":"ready"}),
        &expected,
        &expected,
    ));
    assert!(!resource_state_matches_fixture(
        &expected,
        &serde_json::json!({"state":"loaded","fonts":"loading"}),
        &expected,
    ));
}

#[test]
fn decoration_selectors_match_each_finite_catalog_state() {
    for (state, selector) in [
        ("stacked", ".alert"),
        ("clipped", ".overlay"),
        ("translucent", ".overlay"),
    ] {
        assert!(validate_operation_inventory(&decoration_operation(state, selector)).is_ok());
        assert!(
            validate_operation_inventory(&decoration_operation(state, ".alert,.overlay")).is_err()
        );
    }
}

#[test]
fn all_toc_selector_matches_the_catalog_and_rejects_other_spelling() {
    let canonical = all_toc_operation(".sidebar .toc-item[href^='#']");
    assert!(validate_operation_inventory(&canonical).is_ok());

    let other = all_toc_operation(".sidebar .toc-item[href^=\"#\"]");
    assert!(validate_operation_inventory(&other).is_err());
}
