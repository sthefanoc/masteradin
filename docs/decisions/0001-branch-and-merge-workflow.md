# 0001 — Separate integration from promotion

Accepted for Masteradin. The owner needs a stable production milestone during real-world testing. Task branches isolate implementation and independent review. A green check and approval apply to one revision only. Staging captures integrated results. A temporary branch freezes the exact tested tree for promotion and protects staging if head deletion is enabled. Verify the setting before relying on cleanup.

Use merge commits for promotions to preserve staging ancestry. After promotion, a green production build still tells us nothing about the deployed environment or real content. Only the owner's explicit production verdict permits another phase. Keep task references non-closing so the coordinator can close them on integration. Keep milestone evidence on the promotion PR.

This costs an extra review per phase and requires manual owner action. It avoids unattended releases and accidental inclusion of later work. See the [workflow](../../AGENTS.md).
