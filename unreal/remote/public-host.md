# DesignEase public render hostname

The public editor stays at `https://designease.org/`. Its stills use `https://api.designease.org/house3d-api`, not the Funnel name (the latter resolves privately in the owner’s tailnet).

CloudFront `E1QHWSJGNJY4BQ` (`dbxp52u8xcqgj.cloudfront.net`) serves the A/AAAA aliases in the DesignEase zone. The ACM certificate is DNS validated in us-east-1. CloudFront uses HTTPS port 10000 to the existing Funnel, a 60-second origin read timeout, disabled caching and the managed AllViewerExceptHostHeader policy. Viewer function `designease-render-paths` denies unrelated paths/methods before they can reach the shared Funnel. The origin gate still checks for `https://designease.org`; job validation and serialization remain in the still service. Unreal Remote Control remains loopback-only.

Pages commit `32fa398` changes only the API hostname in the exact previous published root HTML. SHA256 `a66dd8950de6c0274692c055999d7a161147184c0a65398bbee2fcab0978f521`. Roll back by reverting only this Pages change (no force-push); this restores the prior owner-device limitation. If retiring the new host, remove its aliases, then disable/delete the CloudFront distribution separately. Do not change unrelated Funnel routes.

Acceptance: use unmodified system DNS. The old live click showed offline; the new live click on the physical MacBook in a disposable Chrome session returned and displayed a 1600 × 1425 JPEG. The same Unreal editor PID and original House map and mirror-state hashes were confirmed after rendering. Physical iPad and iPhone testing is separate from WebKit emulation.
