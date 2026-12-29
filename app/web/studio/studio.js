const $ = id => document.getElementById(id)
const icons = {
  copy:'M9 9h12v12H9zM5 15H3V3h12v2',
  plus:'M12 5v14M5 12h14', up:'M12 20V4m-7 7 7-7 7 7',
  history:'M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v6l3 2',
  film:'M4 5h11q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2ZM17 10l5-3v10l-5-3',
  ratio:'M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2ZM6 9h3m6 6h3',
  movie:'M3 10h18v10H3zM3 10 2 6l18-4 1 4zM7 5l3 3m3-4 3 3',
  box:'M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5m-9 5v10M7.5 4.5l9 5',
  mountain:'M2 20 10 5l5 9 3-5 5 11zM7 11l3 2 3-2M17 4h1',
  spark:'M10 3Q10 12 2 13q8 1 8 9 1-8 8-9-7-1-8-10ZM19 2v6m-3-3h6'
}
function icon(name) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[name]}"/></svg>`
}
document.querySelectorAll('[data-icon]').forEach(el => el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)))
document.querySelectorAll('[data-close]').forEach(el => el.onclick = () => el.closest('dialog').close())

const input = $('prompt'), mode = $('mode'), ratio = $('ratio')
const chats = []
let chat, busy = false, timer
function notice(text) {
  clearTimeout(timer)
  $('notice').textContent = text
  $('notice').hidden = false
  timer = setTimeout(() => $('notice').hidden = true, 3600)
}
function append(parent, tag, text) {
  const node = document.createElement(tag)
  node.textContent = text
  parent.append(node)
  return node
}
function resize() {
  input.rows = document.body.classList.contains('active') ? 1 : 2
  input.style.height = 'auto'
  input.style.height = input.scrollHeight + 'px'
}
input.oninput = resize
const suggestions = {
  generate: [
    ['movie','水墨短片','拍一支 15 秒的水墨短片，镜头从江面的一圈涟漪缓缓拉远，渔舟穿过晨雾，白鹭从松枝飞向远山。'],
    ['box','产品广告','为一瓶木质调香水拍摄 10 秒广告，清晨的光穿过玻璃瓶，微距镜头从水珠滑向瓶身。'],
    ['mountain','旅行 Vlog','剪一支 15 秒海岛旅行 Vlog，从清晨骑行到落日海岸，用相似的动作衔接每个场景。'],
    ['spark','创意动画','用定格动画拍一只纸折的小鲸鱼，从书桌游进夜空，尾巴扫过的地方亮起星星。']
  ],
  style: [
    ['movie','镜头语言','分析景别、运镜和构图，提炼可复用的拍摄提示词。'],
    ['box','光影质感','提取画面的光源方向、材质和对比度特征。'],
    ['mountain','色彩风格','提炼主色调和调色方法，并选出关键参考画面。'],
    ['spark','剪辑节奏','分析剪辑节奏、转场与音乐的配合方式。']
  ]
}
function sources() { return chat.media[mode.value] }
function showSources() {
  $('files').replaceChildren()
  sources().forEach(({file,url,type}, i) => {
    const name = file?.name || new URL(url).hostname
    const button = append($('files'),'button',(type === 'video' ? '视频 · ' : '图片 · ') + name + ' ×')
    button.type = 'button'
    button.title = '移除 ' + (url || name)
    button.onclick = () => { sources().splice(i,1); showSources() }
  })
}
function updateMode() {
  const style = mode.value === 'style'
  $('format').hidden = $('types').hidden = style
  $('upload').hidden = !style
  $('url').placeholder = style ? '粘贴公开可访问的视频链接' : '粘贴公开可访问的素材链接'
  input.placeholder = style ? '添加一段视频，描述想提取的风格…' : '描述你脑海中的画面，或添加参考素材…'
  $('ideas').replaceChildren()
  for (const [symbol,title,text] of suggestions[mode.value]) {
    const button = append($('ideas'),'button',title)
    button.insertAdjacentHTML('afterbegin',icon(symbol))
    button.onclick = () => {
      input.value = text
      resize()
      input.focus()
    }
  }
  showSources()
}
mode.onchange = updateMode
$('add').onclick = () => {
  $('linkForm').reset()
  $('assets').showModal()
}
function attach(item) {
  if (mode.value === 'style') chat.media.style = [item]
  else sources().push(item)
  $('assets').close()
  showSources()
}
$('linkForm').onsubmit = e => {
  e.preventDefault()
  const type = mode.value === 'style' ? 'video' : new FormData(e.target).get('type')
  attach({type,url:$('url').value})
}
$('video').onchange = e => {
  const file = e.target.files[0]
  if (file) attach({type:'video',file})
}
function openChat(next) {
  if (next && next === chat) return $('archive').close()
  if (busy) return notice('请等待本次请求结束后再切换对话')
  if (chat && next !== chat) Object.assign(chat,{draft:input.value,mode:mode.value,ratio:ratio.value,scroll:$('messages').scrollTop})
  chat = next || {messages:[],media:{style:[],generate:[]}}
  mode.value = chat.mode || 'generate'
  input.value = chat.draft || ''
  ratio.value = chat.ratio || ''
  $('messages').replaceChildren(...chat.messages)
  document.body.classList.toggle('active',!!chat.messages.length)
  updateMode()
  resize()
  $('messages').scrollTop = chat.scroll || 0
  $('archive').close()
}
$('new').onclick = () => openChat()
$('history').onclick = () => {
  $('list').replaceChildren()
  if (!chats.length) append($('list'),'p','暂无对话')
  for (const entry of chats) {
    append($('list'),'button',entry.title).onclick = () => openChat(entry)
  }
  $('archive').showModal()
}
function request(text,style,signal) {
  if (style) {
    const {file,url} = sources()[0]
    const body = new FormData()
    body.append('prompt',text)
    if (file) body.append('video',file)
    else body.append('video_url',url)
    return fetch('/chat/',{method:'POST',signal,body})
  }
  const body = {human:text,picture:[],video:[]}
  for (const {url,type} of sources()) body[type].push(url)
  return fetch('/video_route/generate',{method:'POST',signal,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
}
function heading(reply,title) {
  const row = append(reply,'div','')
  row.className = 'reply-title'
  const stamp = document.querySelector('header .logo').cloneNode(true)
  stamp.setAttribute('aria-hidden','true')
  row.append(stamp)
  append(row,'h2',title)
  return row
}

// Render the heading and emphasis syntax used in video_prompt as text nodes.
function prose(parent,text) {
  const block = append(parent,'div','')
  block.className = 'prose'
  for (const line of text.split(/\r?\n/)) {
    if (!line.trim()) continue
    const title = line.match(/^\s*#{1,6}\s+(.+)/)
    const row = append(block,title ? 'h4' : 'p','')
    const parts = (title ? title[1] : line).split(/\*\*(.+?)\*\*/g)
    parts.forEach((part,i) => i%2 ? append(row,'b',part) : row.append(part))
  }
}

function render(reply,data,style) {
  reply.replaceChildren()
  const title = style ? data.style_template.name : '分镜脚本'
  const header = heading(reply,title)
  const content = [title]
  const fold = (name,meta,text,open=false) => {
    const details = append(reply,'details','')
    details.open = open
    const summary = append(details,'summary',name)
    append(summary,'span',meta)
    prose(details,text)
    content.push(name+'  '+meta,text)
    return details
  }
  if (style) {
    if (data.source_summary) prose(reply,data.source_summary)
    content.push(data.source_summary)
    fold('风格提示词','',data.style_template.prompt,true)
    fold('画面特征','',data.visual_evidence.join('\n'))
    const gallery = append(reply,'div','')
    gallery.className = 'gallery'
    for (const ref of data.reference_images) {
      const figure = append(gallery,'figure','')
      const image = append(figure,'img','')
      image.alt = ref.label
      image.loading = 'lazy'
      if (/^data:image\/(jpeg|png);base64,/.test(ref.image)) image.src = ref.image
      const label = ref.label+' · '+ref.source_time_seconds+' 秒'
      append(figure,'figcaption',label)
      prose(figure,ref.description || ref.reason)
      content.push(label,ref.description || ref.reason)
    }
  } else {
    const total = data.storyboard.reduce((sum,shot) => sum+shot.duration,0)
    append(header,'span',data.storyboard.length+' 镜 · '+total+' 秒')
    const overview = fold('全片设定','',data.global_common,data.global_common.length<=220)
    overview.className = 'overview'
    let start = 0
    for (const shot of data.storyboard) {
      const end = start + shot.duration
      const item = fold('分镜 '+String(shot.index).padStart(2,'0'),start+' – '+end+' 秒',shot.video_prompt)
      item.className = 'shot'
      const preview = shot.video_prompt.split(/\r?\n/).find(line => line.trim() && !line.trim().startsWith('#'))
      if (preview) append(item.firstChild,'em',preview.replaceAll('**',''))
      start = end
    }
    const music = fold('音乐与对白',data.audio.length+' 条音轨',data.music_common)
    for (const track of data.audio) {
      const name = (track.audio_type==='dialogue' ? '对白' : '背景音乐')+' · '+track.duration+' 秒'
      append(music,'h4',name)
      prose(music,track.text)
      content.push(name,track.text)
    }
  }
  const copy = append(header,'button','复制')
  copy.insertAdjacentHTML('afterbegin',icon('copy'))
  copy.title = '复制全部内容'
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(content.join('\n\n'))
      notice('已复制全部内容')
    } catch { notice('无法访问剪贴板，请手动选择文本复制') }
  }
}

function waiting(reply,style,controller) {
  const row = heading(reply,style ? '正在分析画面' : '正在创作视频')
  const elapsed = append(row,'span','00:00')
  elapsed.setAttribute('aria-hidden','true')
  const began = performance.now()
  const timer = setInterval(() => {
    const seconds = Math.floor((performance.now()-began)/1000)
    elapsed.textContent = [Math.floor(seconds/60),seconds%60].map(v=>String(v).padStart(2,'0')).join(':')
  },1000)
  const line = append(reply,'div','')
  line.className = 'wait-line'
  append(line,'span',style ? '正在提取风格与参考帧…' : '分镜与视频生成可能需要几分钟。')
  const stop = append(line,'button','停止等待')
  stop.id = 'stop'
  stop.onclick = () => controller.abort()
  return timer
}
input.onkeydown = e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    $('composer').requestSubmit()
  }
}
function message(text,cls) {
  const node = append($('messages'),'article',text)
  node.className = cls
  chat.messages.push(node)
  return node
}
$('composer').onsubmit = async e => {
  e.preventDefault()
  if (busy) return
  const style = mode.value === 'style', draft = input.value.trim()
  if (style && !sources().length) return $('add').click()
  if (!draft && !style) { input.focus(); return notice('先写下你的创意') }
  const text = (draft || '提取视频风格和关键画面') + (!style && ratio.value ? '\n画幅：' + ratio.value : '')
  busy = true
  document.body.classList.add('active')
  if (!chats.includes(chat)) {
    chat.title = text.slice(0,28)
    chats.unshift(chat)
    if (chats.length > 10) chats.pop()
  }
  const names = sources().map(item => item.file?.name || new URL(item.url).hostname)
  message([text,...names].join('\n'),'user')
  const reply = message('','pending')
  const controller = new AbortController()
  const ticker = waiting(reply,style,controller)
  input.placeholder = '正在处理本次请求…'
  $('send').disabled = true
  $('send').innerHTML = '•••'
  input.readOnly = true
  mode.disabled = ratio.disabled = true
  $('add').disabled = true
  $('files').inert = true
  input.value = ''
  resize()
  $('messages').scrollTop = $('messages').scrollHeight
  let failure = ''
  try {
    const response = await request(text,style,controller.signal)
    if (!response.ok) {
      const error = await response.json().catch(() => ({}))
      failure = response.status < 500 && typeof error.detail === 'string'
        ? error.detail : '请求失败（' + response.status + '），请检查服务及素材。'
      if (!style && response.status >= 500) failure += ' 请先确认任务状态，避免重复生成。'
    } else {
      render(reply,await response.json(),style)
      input.placeholder = '输入新需求，每次发送将独立处理…'
    }
  } catch {
    failure = controller.signal.aborted
      ? '后台任务可能仍在运行，请勿重复提交。'
      : '未收到有效回复，请确认网络和任务状态后再试。'
  } finally {
    clearInterval(ticker)
    reply.className = failure ? 'failure' : 'result'
    if (failure) {
      input.value = draft
      reply.replaceChildren()
      heading(reply,controller.signal.aborted ? '已停止等待' : '未能完成请求')
      prose(reply,failure)
      input.placeholder = '检查素材或修改需求后再发送…'
    }
    busy = input.readOnly = mode.disabled = ratio.disabled = $('add').disabled = $('files').inert = $('send').disabled = false
    $('send').innerHTML = icon('up')
    resize()
  }
}
openChat()
