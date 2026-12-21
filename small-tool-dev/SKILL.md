# 小工具开发流程

- Build small public web tools the way 笔耕 was built, so the next tool reuses the same hosting, deploy, publish and backup path instead of starting over. 笔耕 is the worked example throughout this skill. Paths and values below are the 笔耕 ones. Adapt the names for the new tool and keep the shape.

- A small tool here means a single purpose page with no login, served from the user's own Cloudflare Worker, reached through a custom domain, mirrored on the Beijing server, published source only on GitHub, and backed up as one zip.

## 先给方案再开工

- Give opinions and trade-offs before building anything. The user decides, then the build starts. Never build first and present afterwards.

- Offer two or three options with a recommendation each time, and wait for his tap or reply. Small fixes he already approved do not need a new round.

- For video or visual work, show the storyboard and the prompts first. He approves the storyboard, then rendering starts.

- When a decision needs his call, ask in numbered rounds with a recommended answer per question. Let him answer by tapping or by typing.

## 定落点

- Put the tool on a Cloudflare Worker on the free tier. It serves the page, its own small assets, and the API routes. It costs nothing and has no expiry, with a 100k requests per day cap.

- Buy a custom domain on Alibaba Cloud and point it at the Worker. A custom domain fixes the workers.dev DNS problem in China. Cloudflare free tier has no mainland entry point, so tell the user plainly that access is not 100 percent guaranteed everywhere.

- Keep a second copy on the Beijing Tencent Lighthouse server as the backup link. It serves plain HTTP, so it cannot install as a PWA, and its voice features are device only.

- Publish the source on GitHub as a public repo under his account, MIT licence, source only. Never put live backend URLs, personal payment codes, or secrets in the repo.

- Check reachability from his side before calling a host done. A page that loads on this machine may still time out on his computer without a VPN. Altare cannot host a page because its port 80 is closed to the outside.

## 写页面与部署

- Keep the tool as one page where possible, with its manifest, service worker and icons beside it. Keep the page small enough to deploy.

- Deploy with the tool's own `deploy.py` script. The Worker script cap is 131,072 bytes. Check the current size and the headroom before adding anything. 笔耕 sits at 128,272 bytes with about 2,800 bytes of headroom, so large images must live on the image host, never inlined.

- Back up the page and its deploy files before a risky change, in a dated folder under the tool's `backups/` directory, with a short restore note.

- After each deploy, verify the live page with a real request and a browser check. Check that the new strings are present, that the page loads, and that the manifest, service worker and icons all return 200.

- Sync the Beijing server after every live deploy. Upload the page through the Instabox API to `/data/home/`, then copy it from Instabox to the Beijing server with scp. Never ssh jump directly from this machine.

- Never assume his phone, tablet or browser. Write platform aware copy, split iOS and Android wording, and never hardcode Chrome for Android. A page cannot jump itself out of WeChat, so tell the user to open it in the system browser instead.

## 发版与同步

- Never plain copy the live page to the GitHub staging copy. The live page carries real backend URLs and personal payment codes, and staging is for other people to deploy themselves.

- Apply the endpoint transforms on every staging sync. Leave the TTS and feedback base URLs empty, guard the feedback endpoint, leave donate codes empty, and swap the Worker's `/assets/` image paths back to the image host, because a staging Worker has no `/assets/` route.

- Batch GitHub pushes once a day around 22:00 and wait for his one tap approval before pushing. Never push per change.

- Push binary files through the GitHub web UI. The push tool handles text only, so icons and other binaries need a browser upload.

- Rebuild the backup package whenever the tool changes. Put the live page, deploy script, manifest, service worker, icons, assets, Worker sources, offline version and a full repo copy in one zip. Replace the Drive file in place so the link stays the same. Keep key values out of the zip and record only where to find or reset them.

- Check feedback and open GitHub issues once a day around 09:42. Report only when there is something new. Read only, and never comment or merge without his decision.

## 后端与语音

- Keep each backend as its own small Worker. 笔耕 has a TTS Worker and a feedback Worker behind subdomains of the same custom domain.

- Use Fish Audio `s3-pro-free` for real human voices when the tool reads aloud. Keep Google voice as the automatic fallback. Label voice as Beta when listening alone is less convenient than looking.

- Read the two deploy traps before touching the TTS Worker. The deploy metadata must not include a `bindings` key, because that would wipe the dashboard added API key secret. The deploy script carries held back quota code, so redeploying it would ship the quota gates early.

- Build usage limits but do not deploy them until he finishes acceptance testing. The 笔耕 quota gates are per IP 3,000 chars a day plus a monthly total of 30,000, and they stay undeployed by his decision.

- Keep the feedback token in a file under the tool's own directory, never in the page or in chat.

## 打包成 App

- Offer a PWA first. It is the cheapest install path and needs no store.

- Build an Android APK only when he picks it over a Mini Program or iOS. Read [Android APK build](references/android-apk.md) for the full path, because it needs Altare, JDK 21 and a keystore.

## Available connectors

- [Cloudflare](/opt/hatch/connectors/cloudflare/CONNECTOR.md) for managing Workers, custom domains and DNS.

- [GitHub](/opt/hatch/connectors/github/CONNECTOR.md) for publishing the source repo and pushing text changes.

- [Google Drive](/opt/hatch/connectors/google_drive/CONNECTOR.md) for storing the backup package and the keystore.

- Use `muse.connector_search` to find other connectors and `muse.skill_search` to find related skills.

- If nothing here fits, look on the web for a maintained API or MCP server and set it up with [Custom Connectors and MCPs](/opt/muse/skills/custom-connector-setup/SKILL.md), or build a custom connector.

## Alternatives for better results

- When the Worker size cap blocks a change, move images to the image host and compress comments before cutting features.

- When the custom domain is slow or unreachable in his region, point him at the Beijing server link and keep the Worker as the main link.

- When the page must work with no network at all, build a single file offline version from the staging copy with endpoints already empty, and inline only the images it needs.
