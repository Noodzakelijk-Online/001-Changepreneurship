def test_api_backend_does_not_register_or_serve_the_stale_static_bundle(
    app,
    client,
):
    assert app.static_folder is None
    assert all(rule.endpoint != "static" for rule in app.url_map.iter_rules())

    response = client.get("/static/index.html")

    assert response.status_code == 404
    assert response.is_json
    assert response.get_json() == {"error": "Not found"}
