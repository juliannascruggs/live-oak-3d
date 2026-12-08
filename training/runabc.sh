cd ~/.hermes/skills/real-estate/austin-build-connect-lookup/scripts
T=~/.hermes/projects/live-oak-3d/training/houses
run(){ PLAYWRIGHT_BROWSERS_PATH=$HOME/Library/Caches/ms-playwright uv run --with curl_cffi --with playwright python abc_portal.py "$1" "$T/$2/plans_raw" > "$T/$2/abc.log" 2>&1; sleep 30; }
run "2024-138803 PR" 4513-hank-ave
run "2024-035776 PR" 803-herndon-ln
run "2024-110348 PR" 4700-banister-ln
echo done > $T/abc.done
