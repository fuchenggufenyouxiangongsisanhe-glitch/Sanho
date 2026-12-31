// Cloudflare Pages Function: send visitors (and search engines) from the old
// website addresses, e.g. /goods.php?act=view&id=372, to the matching new page.
// Only *.php requests reach this function (see _routes.json written by the build).
let map;
export async function onRequest(context) {
  const url = new URL(context.request.url);
  if (!url.pathname.endsWith('.php')) return context.next();
  if (!map) {
    const res = await context.env.ASSETS.fetch(new URL('/old-redirects.json', url));
    map = res.ok ? await res.json() : {};
  }
  const path = url.pathname.replace(/^\/+/, '');
  const p = url.searchParams;
  const tries = [];
  if (p.get('act') === 'view' && p.get('id')) tries.push(`${path}?act=view&id=${p.get('id')}`);
  if (p.get('cid')) tries.push(`${path}?cid=${p.get('cid')}`);
  tries.push(path);
  for (const k of tries) {
    if (map[k] !== undefined) return Response.redirect(new URL('/' + map[k].replace(/index\.html$/, ''), url).toString(), 301);
  }
  return Response.redirect(new URL('/', url).toString(), 302);
}
