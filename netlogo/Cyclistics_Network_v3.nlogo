;; Experimental independent V3 cellular network.
;; One-second ticks, schematic cells, not real NYC geometry or calibrated safety.
breed [cyclists cyclist]
globals [arrival-draws requested-arrivals pending-arrivals departed-count
  queue-now max-queue total-stopped detour-count jobs active-jobs
  crew-id crew-left blocked-cells]

to setup
  clear-all
  random-seed seed-value
  set-default-shape cyclists "bicycle"
  set arrival-draws n-values run-length [i -> random-float 1]
  set jobs (list (list 1 5 20 blockage-duration)
                 (list 2 11 25 blockage-duration)
                 (list 3 17 60 blockage-duration))
  set active-jobs []
  set blocked-cells []
  set crew-id 0
  set crew-left 0
  paint-network
  reset-ticks
end

to paint-network
  ask patches [
    set pcolor gray + 2
    if pycor = 0 or pycor = 3 [ set pcolor green + 1 ]
    if member? pxcor [0 6 12] and pycor > 0 and pycor < 3 [
      set pcolor gray
    ]
    if pycor = 0 and member? pxcor blocked-cells [ set pcolor orange ]
  ]
end

to-report job-priority [j]
  let cell-x item 1 j
  report (2 * count cyclists with [ycor = 0 and xcor >= cell-x - 5 and xcor < cell-x]) +
    ((ticks - item 2 j) / 15)
end

to start-crew
  if crew-id != 0 or empty? active-jobs [ stop ]
  let selected first active-jobs
  if priority-enabled = 1 [
    foreach active-jobs [ j ->
      if job-priority j > job-priority selected [ set selected j ]
    ]
  ]
  set crew-id item 0 selected
  set crew-left item 3 selected
end

to go
  if ticks >= run-length [ stop ]
  foreach jobs [ j ->
    if blockage-enabled = 1 and item 2 j = ticks [
      set active-jobs lput j active-jobs
    ]
  ]
  set blocked-cells map [j -> item 1 j] active-jobs
  start-crew
  if item ticks arrival-draws < arrival-rate-per-hour / 3600 [
    set requested-arrivals requested-arrivals + 1
    set pending-arrivals pending-arrivals + 1
  ]
  if pending-arrivals > 0 and not any? cyclists-on patch 0 0 [
    create-cyclists 1 [
      setxy 0 0
      set heading 90
      set color blue
      set size 0.9
    ]
    set pending-arrivals pending-arrivals - 1
  ]
  set queue-now pending-arrivals
  foreach (sort-by [[a b] ->
    ifelse-value ([xcor] of a = [xcor] of b)
      [[who] of a < [who] of b]
      [[xcor] of a > [xcor] of b]] (sort cyclists)) [ rider ->
    ask rider [ move-rider ]
  ]
  set total-stopped total-stopped + queue-now
  set max-queue max (list max-queue queue-now)
  if crew-id != 0 [
    set crew-left crew-left - 1
    if crew-left = 0 [
      set active-jobs filter [j -> item 0 j != crew-id] active-jobs
      set crew-id 0
    ]
  ]
  set blocked-cells map [j -> item 1 j] active-jobs
  paint-network
  tick
  if not conservation-ok? [ error "V3 conservation failed" ]
  if not spacing-ok? [ error "V3 cell exclusion failed" ]
end

to move-rider
  if xcor = max-pxcor [
    set departed-count departed-count + 1
    die
  ]
  let nx xcor + 1
  let ny ycor
  if detour-enabled = 1 and member? xcor [0 6 12] [
    let here xcor
    let ahead not empty? filter [b -> b > here and b <= here + 6] blocked-cells
    let other-y 3 - ycor
    if ((ycor = 0 and ahead) or (ycor = 3 and not ahead)) and
       not any? cyclists-on patch xcor other-y [
      set nx xcor
      set ny other-y
    ]
  ]
  ifelse (any? cyclists-on patch nx ny) or (ny = 0 and member? nx blocked-cells) [
    set queue-now queue-now + 1
    set color yellow
  ] [
    if ycor = 0 and ny = 3 [ set detour-count detour-count + 1 ]
    setxy nx ny
    set color blue
  ]
end

to-report conservation-ok?
  report requested-arrivals = departed-count + pending-arrivals + count cyclists
end

to-report spacing-ok?
  report not any? patches with [count cyclists-here > 1]
end
@#$#@#$#@
GRAPHICS-WINDOW
261
10
929
240
-1
-1
35.0
1
10
1
1
1
0
0
0
1
0
18
-1
4
1
1
1
ticks
30.0

BUTTON
10
10
242
44
Setup
setup
NIL
1
T
OBSERVER
NIL
NIL
NIL
NIL
1

BUTTON
10
49
242
83
Go
go
T
1
T
OBSERVER
NIL
NIL
NIL
NIL
0

SLIDER
10
90
242
123
arrival-rate-per-hour
arrival-rate-per-hour
0
1800
900.0
30
1
cyclists/hr
HORIZONTAL

SLIDER
10
129
242
162
blockage-enabled
blockage-enabled
0
1
1.0
1
1
0=off 1=on
HORIZONTAL

SLIDER
10
168
242
201
blockage-duration
blockage-duration
5
120
45.0
5
1
seconds
HORIZONTAL

SLIDER
10
207
242
240
seed-value
seed-value
0
9999
754.0
1
1
NIL
HORIZONTAL

SLIDER
10
246
242
279
run-length
run-length
100
1800
300.0
100
1
seconds
HORIZONTAL

SLIDER
10
285
242
318
detour-enabled
detour-enabled
0
1
1.0
1
1
0=wait 1=detour
HORIZONTAL

SLIDER
10
324
242
357
priority-enabled
priority-enabled
0
1
1.0
1
1
0=FIFO 1=priority
HORIZONTAL

MONITOR
10
365
242
410
Conservation
conservation-ok?
0
1
11

MONITOR
10
415
242
460
Cell exclusion
spacing-ok?
0
1
11

MONITOR
260
255
365
300
Arrived
requested-arrivals
0
1
11

MONITOR
370
255
475
300
Departed
departed-count
0
1
11

MONITOR
480
255
585
300
Stopped
queue-now
0
1
11

MONITOR
590
255
695
300
Peak queue
max-queue
0
1
11

MONITOR
700
255
810
300
Detours
detour-count
0
1
11

MONITOR
815
255
929
300
Crew job ID
crew-id
0
1
11

PLOT
260
320
929
525
Stopped cyclists
Time (seconds)
Stopped riders
0.0
300.0
0.0
10.0
true
false
"" ""
PENS
"stopped" 1.0 0 -2674135 true "" "plot queue-now"

TEXTBOX
260
535
929
580
Independent experimental network: two bike corridors, three blocks, shared clearance crew. No cars; no real safety or geography claims.
12
0.0
1
@#$#@#$#@
## WHAT IS IT?

Independent V3 cellular bicycle network. Two parallel corridors connect at x=0,6,12. Three jobs arrive at ticks 20,25,60; one nonpreemptive crew clears them. Switch between FIFO/priority and wait/detour. Setup resets seeded demand. No motor traffic or field validation. This native model is not synchronized to the Python optimizer or Java runtime. See docs/v3_adaptive_lab.md.
@#$#@#$#@
default
true
0
Polygon -7500403 true true 150 5 40 250 150 205 260 250

bicycle
false
0
Circle -7500403 false true 23 164 105
Circle -7500403 false true 173 164 105
Line -7500403 true 75 218 142 133
Line -7500403 true 142 133 225 217
Line -7500403 true 225 217 75 217
Line -7500403 true 75 217 169 215
Line -7500403 true 169 215 142 133
Line -7500403 true 126 126 157 126
Line -7500403 true 217 216 214 118
Line -7500403 true 214 118 252 118

car
false
0
Polygon -7500403 true true 40 120 75 70 210 70 255 120 260 180 40 180
Rectangle -16777216 true false 65 95 115 130
Circle -16777216 true false 70 175 48
Circle -16777216 true false 195 175 48

truck
false
0
Rectangle -7500403 true true 20 110 197 210
Polygon -7500403 true true 197 130 254 130 283 167 283 210 197 210
Rectangle -16777216 true false 212 137 249 163
Circle -16777216 true false 57 193 53
Circle -16777216 true false 205 193 53
Circle -7500403 true true 67 203 33
Circle -7500403 true true 215 203 33
@#$#@#$#@
NetLogo 6.3.0
@#$#@#$#@
@#$#@#$#@
@#$#@#$#@
@#$#@#$#@
@#$#@#$#@
default
0.0
-0.2 0 0.0 1.0
0.0 1 1.0 0.0
0.2 0 0.0 1.0
link direction
true
0
Line -7500403 true 150 150 90 180
Line -7500403 true 150 150 210 180
@#$#@#$#@
0
@#$#@#$#@
