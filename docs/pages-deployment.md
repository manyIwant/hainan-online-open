# GitHub Pages 交付边界

固定地址是 <https://manyiwant.github.io/hainan-online-open/>。`.github/workflows/pages.yml` 只把 `pages/` 中的交接页和构建证明发布到 Pages。每次推送先运行 `scripts/pages_audit.py`，再生成 Pages artifact，最后由 `actions/deploy-pages` 发布。

## 为什么没有把 8815 游戏放到 Pages

真实 8815 客户端、签名底包和 `CONVERGENCE-III-8815-dev-router.private.zip` 不在仓库，也没有公开再分发许可。`8815/bootstrap.py` 必须在获授权的 Mac 上验证外部工具和签名，再由本机 8818 服务挂载原生客户端。`8815/bundle/runtime/entry.mjs` 会拒绝非 `127.0.0.1:8818` 的来源，并通过 `__hoBridge` 连接真实引擎。GitHub Pages 是静态托管，不能启动这个服务。修改 guard 或上传底包会破坏授权边界，也不会产生真实 8815 运行环境。

因此 Pages 页面显示版本、提交号和构建时间，并给出本机启动入口。它不是可玩游戏，也不把自动化模拟或离线渲染当成游玩验收。

## 回滚

Pages 部署由 GitHub Pages 保留历史 deployment。发现构建问题时，在仓库 **Actions → Publish 8815 Pages handoff** 重新运行已知通过的历史 workflow run，即可把同一 artifact 重新部署。先检查该 run 的 `public release boundary` 审计步骤，再执行部署。新提交必须重新通过审计，私有底包和凭据永远不进入 artifact。
