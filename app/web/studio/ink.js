(() => {
  const canvas = document.getElementById('ink')
  const ctx = canvas.getContext('2d')
  const motion = document.getElementById('motion')
  const composer = document.getElementById('composer')
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  const {sin,cos,PI} = Math
  const tau = 2 * PI
  let still = reduced.matches
  let width, height, portrait, frame, last = 0, clock = 0
  const drops = []
  const petals = Array.from({length:36}, () => ({
    start:Math.random(), phase:Math.random()*tau, speed:.035 + Math.random()*.055,
    size:3 + Math.random()*6
  }))

  // Paint one reusable wash of overlapping, translucent clouds.
  const mist = document.createElement('canvas')
  mist.width = 720
  mist.height = 160
  const brush = mist.getContext('2d')
  for (let i = 0; i < 130; i++) {
    const x = 80 + Math.random()*560
    const y = 80 + 19*sin(x/60) + Math.random()*36 - 18
    const gradient = brush.createRadialGradient(x,y,0,x,y,54)
    gradient.addColorStop(0,'rgba(255,251,243,.21)')
    gradient.addColorStop(1,'rgba(255,251,243,0)')
    brush.fillStyle = gradient
    brush.fillRect(x-54,y-54,108,108)
  }

  function clouds(t) {
    for (let i=0; i<5; i++) {
      const x = ((t*.028+i*.41)%1.9)-.85
      const y = portrait ? [.17,.64,.69,.22,.72][i] : [.25,.54,.66,.31,.48][i]
      ctx.globalAlpha = .68
      ctx.drawImage(mist,x*width,(y+.02*sin(t*.48+i))*height,width*.85,height*.18)
    }
    ctx.globalAlpha = 1
  }

  function shape(color,path) {
    ctx.fillStyle = color
    ctx.fill(new Path2D(path))
  }

  // Wings hinge at the shoulder. The tips trail the wrist on each beat.
  function wing(phase,far) {
    const elbow = 21*sin(phase)
    const tip = elbow + 19*sin(phase-.55)
    const reach = far ? 3 : -8
    ctx.save()
    ctx.translate(reach,far ? -2 : 0)
    ctx.beginPath()
    ctx.moveTo(-10,2)
    ctx.quadraticCurveTo(-13,elbow,-24,tip)
    for (let i=0; i<7; i++) {
      const x = -24 + i*4
      const y = tip + (elbow-tip)*i*.07
      ctx.quadraticCurveTo(x-3,y+10*sin(phase-.9),x+4,y)
    }
    ctx.quadraticCurveTo(13,elbow,10,1)
    ctx.fillStyle = far ? '#55554e' : '#252522'
    ctx.fill()
    ctx.beginPath()
    ctx.moveTo(-12,2)
    ctx.quadraticCurveTo(-4,elbow*.55,1,tip*.78)
    ctx.quadraticCurveTo(13,elbow,10,1)
    ctx.fillStyle = far ? '#cbc8bd' : '#fffcf2'
    ctx.fill()
    ctx.restore()
  }

  function crane(x,y,scale,phase,direction,pitch) {
    ctx.save()
    ctx.translate(x,y+sin(phase)*2*scale)
    ctx.scale(direction*scale,scale)
    ctx.rotate(pitch)
    wing(phase+.28,true)
    shape('#282724','M-10 2L-50 7L-51 6L-15 1L-48 3L-51 2L-10 0Z')
    shape('#292825','M2 -3Q18 1 31 -7Q35 -10 39 -7L52 -6L38 -5Q36 -4 32 -4Q18 6 3 4Z')
    shape('#fffef4','M-20 3Q-7 -9 13 -3Q14 7 -20 3')
    shape('#b62e1d','M31 -7Q35 -12 39 -7Z')
    wing(phase,false)
    ctx.restore()
  }

  const random = (low,high) => low + Math.random()*(high-low)
  const flights = [null,null]

  function planFlight(t,far,first) {
    const count = Math.floor(random(far ? 5 : 3,far ? 10 : 7))
    const direction = Math.random()<.5 ? -1 : 1
    const interval = far ? random(17,25) : random(9,15)
    const duration = interval*(portrait ? .73 : 1)
    const spacing = far ? .027 : .082
    const side = Math.random()<.5 ? 1 : -1
    const birds = Array.from({length:count},(_,i) => {
      const row = Math.ceil(i/2)
      return {
        lag:row*spacing*(i%2 ? 1 : 1.18),
        offset:row*(i%2 ? side : -side)*(far ? .009 : .023),
        scale:random(.84,1.06)*(1-row*.07),
        beat:random(3.6,4.5), phase:random(0,tau)
      }
    })
    return {
      start:first ? t-duration*(far ? random(.35,.84) : random(-.13,.22)) : t+random(2,far ? 10 : 7),
      direction,duration,birds,
      altitude:far ? random(.195,.234) : random(.13,.185),
      rise:random(-.055,.055),curve:random(.014,.042),phase:random(0,tau),
      size:far ? random(.12,.2) : random(.64,.96)
    }
  }

  function flock(t) {
    for (let layer=0;layer<flights.length;layer++) {
      const far = layer===1
      const flight = flights[layer] ??= planFlight(t,far,true)
      const {start,duration,direction,birds,altitude,rise,curve,phase,size} = flight
      if (t<start) continue
      const progress = (t-start)/duration-.12
      if (progress>1.12+birds.at(-1).lag) {
        flights[layer] = planFlight(t,far,false)
        continue
      }
      // Followers trace the leader's curve with a delay, keeping their V formation.
      const unit = Math.min(1.13,width/780,height/640)*size
      const amplitude = Math.min(height,width*.85)
      for (const bird of birds) {
        const u = progress-bird.lag
        if (u<-.12 || u>1.12) continue
        const x = width*(direction===1 ? u : 1-u)
        const angle = phase+u*4.2
        const y = altitude*height+amplitude*(bird.offset+rise*(u-.5)+curve*sin(angle))
        const pitch = Math.atan((rise+4.2*curve*cos(angle))*amplitude/width)
        const beat = bird.phase+t*bird.beat
        if (far) {
          const span = 52*unit*bird.scale
          ctx.save()
          ctx.translate(x,y)
          ctx.rotate(pitch*direction)
          ctx.scale(span,span)
          ctx.fillStyle = '#373831c9'
          const tip = .4*sin(beat)-.24
          ctx.beginPath()
          ctx.moveTo(-1,tip)
          ctx.quadraticCurveTo(-.42,tip-.21,0,0)
          ctx.quadraticCurveTo(.42,tip-.21,1,tip)
          ctx.quadraticCurveTo(.4,tip,.0,.24)
          ctx.quadraticCurveTo(-.4,tip,-1,tip)
          ctx.fill()
          ctx.restore()
        } else {
          crane(x,y,unit*bird.scale,beat,direction,pitch)
        }
      }
    }
  }

  function wind(t) {
    for (const {start,speed,phase,size} of petals) {
      const age = (start+t*speed)%1
      const x = (age*1.25-.12)*width + 36*sin(t+phase)
      const y = ((phase/tau+.49*age)%1)*height + 22*cos(phase+1.6*t)
      ctx.save()
      ctx.translate(x,y)
      ctx.rotate(phase+t*1.6)
      ctx.scale(size*(portrait ? .68 : 1),size*(.28+.66*cos(t*2.2+phase)))
      ctx.globalAlpha = .36+size*.052
      ctx.fillStyle = phase>3 ? '#ac3524' : '#d97a51'
      ctx.beginPath()
      ctx.moveTo(-1,0)
      ctx.bezierCurveTo(-.6,-.7,.76,-.66,1,.12)
      ctx.quadraticCurveTo(.72,.83,-1,0)
      ctx.fill()
      ctx.restore()
    }
  }

  function ripple(x,y,r,alpha,flat) {
    ctx.strokeStyle = 'rgba(52,57,51,'+alpha+')'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.ellipse(x,y,r,r*flat,0,.08,PI-.12)
    ctx.moveTo(x+r*cos(PI+.13),y+r*flat*sin(PI+.13))
    ctx.ellipse(x,y,r,r*flat,0,PI+.13,tau-.05)
    ctx.stroke()
  }

  function water(t) {
    // Match the two painting compositions and the ultrawide cover crop.
    const scaleY = Math.max(height,width/1.6)
    const y = width >= 2*height ? scaleY*.895-(scaleY-height)*.62 : height*(portrait ? .91 : .895)
    for (let i=0; i<4; i++) {
      const a = (t*.24+i*.25)%1
      ripple(width*(portrait ? .51 : .575),y,width*(.045+a*(portrait ? .32 : .125)),.4*sin(a*PI),.089)
    }
    for (let i=drops.length-1; i>=0; i--) {
      const drop = drops[i]
      const age = (t-drop.time)/drop.life
      if (age>1) { drops.splice(i,1); continue }
      const r = drop.radius*Math.sqrt(age)
      if (drop.click) {
        ripple(drop.x,drop.y,r,.55*(1-age),.34)
        ripple(drop.x,drop.y,r*.76,.28*(1-age),.34)
      } else {
        ctx.fillStyle = 'rgba(42,46,39,' + .38*(1-age)**2 + ')'
        ctx.beginPath()
        ctx.arc(drop.x,drop.y,r,0,tau)
        ctx.fill()
      }
    }
  }

  function paint(now) {
    if (now-last >= 1000/30) {
      clock += Math.min(80,now-last)/1000
      last = now
      ctx.clearRect(0,0,width,height)
      clouds(clock)
      flock(clock)
      wind(clock)
      water(clock)
    }
    frame = requestAnimationFrame(paint)
  }
  function sync() {
    cancelAnimationFrame(frame)
    frame = null
    ctx.clearRect(0,0,width,height)
    drops.length = 0
    if (!still && !document.hidden) {
      frame = requestAnimationFrame(paint)
    }
  }
  function toggle(value) {
    still = value
    document.body.classList.toggle('still',still)
    motion.title = still ? '播放画境' : '暂停画境'
    motion.setAttribute('aria-label',motion.title)
    sync()
  }
  function addDrop(event,click) {
    if (!frame || event.target.closest('button,dialog,form,nav,#messages')) return
    const x = event.clientX, y = event.clientY
    const prev = drops.at(-1)
    if (!click && prev && Math.hypot(x-prev.x,y-prev.y)<7) return
    drops.push({x,y,click,time:clock,life:click ? 1.4 : .72,radius:click ? 126 : 4+Math.random()*14})
    if (drops.length>64) drops.shift()
  }
  window.addEventListener('pointermove', e => addDrop(e,false))
  window.addEventListener('pointerdown', e => addDrop(e,true))
  composer.addEventListener('pointermove',e => {
    if (!still) composer.style.setProperty('--brush',e.clientX-composer.getBoundingClientRect().left+'px')
  })
  new ResizeObserver(() => {
    const scale = Math.min(devicePixelRatio,1.5)
    width = canvas.clientWidth
    height = canvas.clientHeight
    portrait = width<=height
    canvas.width = width*scale
    canvas.height = height*scale
    ctx.setTransform(scale,0,0,scale,0,0)
    sync()
  }).observe(canvas)
  motion.onclick = () => toggle(!still)
  reduced.onchange = e => toggle(e.matches)
  document.addEventListener('visibilitychange',sync)
  new MutationObserver(sync).observe(document.body,{attributes:true,attributeFilter:['class']})
  toggle(reduced.matches)
})()
