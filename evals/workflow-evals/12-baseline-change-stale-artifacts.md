# WF-12: Baseline change stale artifacts

## Setup
Approve baseline `1.0.0` → `1.1.0` component split; HLD still references `1.0.0`.

## Pass criteria
`validate --target artifacts` or impact analysis flags approved HLD as stale / requires update.