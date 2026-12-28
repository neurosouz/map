import html, json, re
BASE='https://meatmap.neurosouz.com/'
IMAGE='preview-e6ad9e3bd556.jpg'
def landing(row):
    kind,key,title,description=[row[k] for k in ('kind','id','title','description')]
    url=kind+'/'+key+'/'
    esc=lambda s:html.escape(s,quote=True)
    tags=[('og:url',BASE+url),('og:type','article' if kind=='article' else 'website'),('og:title',title),
          ('og:description',description),('og:image',BASE+IMAGE),('og:image:type','image/jpeg'),
          ('og:image:width','1200'),('og:image:height','630'),('og:image:alt','НЕЙРОСОЮЗ · Карта знаний'),
          ('og:locale','ru_RU'),('og:site_name','НЕЙРОСОЮЗ'),('twitter:card','summary_large_image'),
          ('twitter:title',title),('twitter:description',description),('twitter:image',BASE+IMAGE)]
    meta='\n'.join('<meta '+('property' if k.startswith('og:') else 'name')+'="'+k+'" content="'+esc(v)+'">' for k,v in tags)
    return f'''<!doctype html><html lang="ru"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · НЕЙРОСОЮЗ</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{BASE+url}">
{meta}
<meta name="referrer" content="no-referrer">
<style>html,body,iframe{{display:block;margin:0;width:100%;height:100%;border:0}}noscript{{font:16px/1.5 system-ui}}</style>
<noscript><style>iframe{{display:none}}</style></noscript>
</head><body>
<noscript><h1>{esc(title)}</h1><p>{esc(description)}</p><a href="https://github.com/neurosouz/library">Библиотека Нейросоюза на GitHub</a></noscript>
<iframe title="{esc(title)}" src="../../index.html#{url}"></iframe>
</body></html>'''.encode()

