/* 공통 스크립트: 지표 카드, 선 그래프, 암호화폐 시세 */
(function () {
  "use strict";

  // ?adpreview 로 접속하면 광고 슬롯 위치를 점선으로 표시
  if (/[?&]adpreview\b/.test(location.search)) {
    document.documentElement.classList.add("ad-preview");
  }
  document.querySelectorAll("[data-year]").forEach((el) => (el.textContent = new Date().getFullYear()));

  const fmt = (v, digits) =>
    v == null || isNaN(v) ? "–" : Number(v).toLocaleString("ko-KR", { minimumFractionDigits: digits, maximumFractionDigits: digits });

  const DIGITS = { "%": 2, "%p": 2, "원": 2, "pt": 2, "": 0 };

  function deltaHtml(chg, unit, label) {
    if (chg == null) return `<span class="flat">${label} –</span>`;
    const cls = chg > 0 ? "up" : chg < 0 ? "down" : "flat";
    const arrow = chg > 0 ? "▲" : chg < 0 ? "▼" : "–";
    const u = unit === "%" ? "%p" : unit;
    return `<span class="${cls}">${label} ${arrow} ${fmt(Math.abs(chg), DIGITS[unit] ?? 2)}${u}</span>`;
  }

  // 사이트가 하위 경로(예: /my-investment-dashboard/)에 배포돼도 동작하도록 스크립트 위치 기준으로 계산
  const DATA_URL = new URL("../data/macro.json", document.currentScript.src).href;
  let macroPromise;
  function loadMacro() {
    macroPromise ||= fetch(DATA_URL, { cache: "no-cache" }).then((r) => {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
    return macroPromise;
  }

  /* ---------- 지표 카드 ---------- */
  function renderTiles(data) {
    document.querySelectorAll("[data-series-tile]").forEach((el) => {
      const s = data.series[el.dataset.seriesTile];
      if (!s) return;
      el.hidden = false;
      const l = s.latest;
      const value = l.display ?? fmt(l.value, DIGITS[s.unit] ?? 2);
      const first = s.step
        ? `<div class="delta">${deltaHtml(l.last_change_delta, s.unit, "최근 변경")} <span class="flat">(${l.last_change_date})</span></div>`
        : `<div class="delta">${deltaHtml(l.chg_1d, s.unit, "전일")}</div>`;
      el.innerHTML = `
        <div class="label">${s.name}</div>
        <div class="value">${value}<small style="font-size:15px;font-weight:600"> ${l.label ?? s.unit}</small></div>
        ${first}
        <div class="delta">${deltaHtml(l.chg_1y, s.unit, "1년 전 대비")}</div>
        <div class="asof">${l.date} 기준${s.attrib ? ` · 출처: <a href="${s.attrib.url}" target="_blank" rel="noopener">${s.attrib.text}</a>` : ""}</div>`;
    });
    document.querySelectorAll("[data-fng-meter]").forEach((el) => {
      const s = data.series[el.dataset.fngMeter];
      if (s) renderFngMeter(el, s);
    });
    document.querySelectorAll("[data-generated]").forEach((el) => {
      el.textContent = new Date(data.generated_at).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" });
    });
  }

  /* ---------- 공포·탐욕 미터 ---------- */
  const FNG_ZONES = [
    [0, 25, "극단적 공포", "var(--fng-1)"],
    [25, 45, "공포", "var(--fng-2)"],
    [45, 55, "중립", "var(--fng-3)"],
    [55, 75, "탐욕", "var(--fng-4)"],
    [75, 100, "극단적 탐욕", "var(--fng-5)"],
  ];
  function renderFngMeter(el, s) {
    const l = s.latest;
    const v = l.value;
    const at = (days) => {
      const target = new Date(new Date(l.date) - days * 864e5).toISOString().slice(0, 10);
      const p = s.points.filter((q) => q[0] <= target).at(-1);
      return p ? p[1] : null;
    };
    const zoneOf = (x) => (FNG_ZONES.find((z) => x < z[1]) || FNG_ZONES.at(-1))[2];
    const past = [["전일", 1], ["1주 전", 7], ["1달 전", 30], ["1년 전", 365]]
      .map(([t, d]) => [t, at(d)])
      .filter(([, x]) => x != null);
    el.innerHTML = `
      <div class="fng-head"><span class="fng-value">${v}</span><span class="fng-label">${l.label ?? zoneOf(v)}</span></div>
      <div class="fng-track" role="img" aria-label="0~100 중 ${v}, ${l.label ?? zoneOf(v)}">
        ${FNG_ZONES.map(([a, b, , c]) => `<span style="flex:${b - a};background:${c}"></span>`).join("")}
        <i class="fng-marker" style="left:${v}%"></i>
      </div>
      <div class="fng-scale">${FNG_ZONES.map(([a, b, name]) => `<span style="flex:${b - a}">${name}</span>`).join("")}</div>
      <table class="fng-past"><tbody>${past
        .map(([t, x]) => `<tr><td>${t}</td><td>${x}</td><td class="muted">${zoneOf(x)}</td></tr>`)
        .join("")}</tbody></table>
      <p class="muted">${l.date} 기준 · 출처: <a href="${s.attrib?.url ?? "#"}" target="_blank" rel="noopener">${s.attrib?.text ?? s.source}</a> Crypto Fear &amp; Greed Index</p>`;
  }

  /* ---------- 선 그래프 (SVG, 크로스헤어 + 툴팁) ---------- */
  const RANGES = { "1M": 31, "6M": 183, "1Y": 366, "3Y": 1096, "10Y": 3660, "전체": Infinity };

  function lineChart(root, data) {
    // 데이터가 없는 시리즈(예: 인증키 미등록)는 빼고 그린다
    const keys = root.dataset.chart.split(",").filter((k) => data.series[k]);
    if (!keys.length) return;
    const series = keys.map((k, i) => ({ key: k, color: `var(--series-${i + 1})`, ...data.series[k] }));
    const unit = series[0].unit;
    const digits = DIGITS[unit] ?? 2;
    const showZero = root.hasAttribute("data-zero");
    let range = root.dataset.range || "1Y";
    const spanDays = Math.max(...series.map((s) => (new Date(s.points.at(-1)[0]) - new Date(s.points[0][0])) / 864e5));
    // 10년보다 긴 데이터가 있을 때만 '전체' 버튼 표시
    const rangeKeys = Object.keys(RANGES).filter((r) => RANGES[r] !== Infinity || spanDays > 3700);

    // 범위 버튼
    const head = document.createElement("div");
    head.className = "chart-head";
    head.innerHTML =
      `<div class="legend">${series.length > 1 ? series.map((s) => `<span><i style="background:${s.color}"></i>${s.name}</span>`).join("") : ""}</div>` +
      `<div class="ranges" role="group" aria-label="기간">${rangeKeys
        .map((r) => `<button type="button" data-r="${r}" aria-pressed="${r === range}">${r}</button>`)
        .join("")}</div>`;
    const box = document.createElement("div");
    box.className = "chart";
    const tip = document.createElement("div");
    tip.className = "tooltip";
    root.append(head, box);

    head.addEventListener("click", (e) => {
      const b = e.target.closest("button[data-r]");
      if (!b) return;
      range = b.dataset.r;
      head.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
      draw();
    });

    function draw() {
      const W = Math.max(320, box.clientWidth || root.clientWidth);
      const H = W < 560 ? 240 : 300;
      const M = { t: 12, r: series.length > 1 ? 56 : 48, b: 26, l: 44 };
      const last = series.map((s) => s.points.at(-1)[0]).sort().at(-1);
      const from = RANGES[range] === Infinity ? "0000" : new Date(new Date(last) - RANGES[range] * 864e5).toISOString().slice(0, 10);
      const sets = series.map((s) => {
        const pts = s.points.filter((p) => p[0] >= from);
        if (s.step) {
          // 계단형: 구간 시작 시점의 값을 앞에 붙이고, 마지막 값을 끝까지 연장
          const before = s.points.filter((p) => p[0] < from).at(-1);
          if (before) pts.unshift([from, before[1]]);
          if (pts.length && pts.at(-1)[0] < last) pts.push([last, pts.at(-1)[1]]);
        }
        return pts;
      });
      const live = sets.filter((pts) => pts.length);

      let min = Infinity, max = -Infinity;
      live.forEach((pts) => pts.forEach(([, v]) => { if (v < min) min = v; if (v > max) max = v; }));
      if (showZero) { min = Math.min(min, 0); max = Math.max(max, 0); }
      const pad = (max - min) * 0.08 || 1;
      min -= pad; max += pad;
      // 0~100 처럼 고정 축이 필요한 지표
      if (root.dataset.ymin != null) min = +root.dataset.ymin;
      if (root.dataset.ymax != null) max = +root.dataset.ymax;

      const t0 = Math.min(...live.map((pts) => +new Date(pts[0][0])));
      const t1 = +new Date(last);
      const x = (d) => M.l + ((+new Date(d) - t0) / (t1 - t0 || 1)) * (W - M.l - M.r);
      const y = (v) => M.t + (1 - (v - min) / (max - min)) * (H - M.t - M.b);

      // 눈금
      const step = niceStep((max - min) / 4);
      const ticks = [];
      for (let v = Math.ceil(min / step) * step; v <= max; v += step) ticks.push(+v.toFixed(6));
      const xt = [];
      const nX = W < 560 ? 3 : 5;
      for (let i = 0; i <= nX; i++) xt.push(new Date(t0 + (i / nX) * (t1 - t0)).toISOString().slice(0, 10));
      const shown = (t1 - t0) / 864e5;
      const xlabel = (d) => (shown > 3700 ? d.slice(0, 4) : shown > 400 ? d.slice(0, 7).replace("-", ".") : d.slice(5).replace("-", "."));

      let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${series.map((s) => s.name).join(", ")} 추이 그래프">`;
      ticks.forEach((v) => {
        svg += `<line class="gridline" x1="${M.l}" x2="${W - M.r}" y1="${y(v)}" y2="${y(v)}"/>`;
        svg += `<text x="${M.l - 6}" y="${y(v) + 4}" text-anchor="end">${fmt(v, step < 1 ? (step < 0.1 ? 2 : 1) : 0)}</text>`;
      });
      if (showZero && min < 0) svg += `<line class="zero" x1="${M.l}" x2="${W - M.r}" y1="${y(0)}" y2="${y(0)}"/>`;
      svg += `<line class="baseline" x1="${M.l}" x2="${W - M.r}" y1="${H - M.b}" y2="${H - M.b}"/>`;
      xt.forEach((d, i) => {
        const anchor = i === 0 ? "start" : i === xt.length - 1 ? "end" : "middle";
        svg += `<text x="${x(d)}" y="${H - 8}" text-anchor="${anchor}">${xlabel(d)}</text>`;
      });
      sets.forEach((pts, i) => {
        let dpath = "";
        pts.forEach((p, j) => {
          const X = x(p[0]).toFixed(1), Y = y(p[1]).toFixed(1);
          if (!j) dpath += `M${X},${Y}`;
          else if (series[i].step) dpath += `H${X}V${Y}`;
          // 100일 넘게 비는 구간(예: 30년물 발행 중단 2002~2006)은 선을 끊는다
          else if (+new Date(p[0]) - +new Date(pts[j - 1][0]) > 100 * 864e5) dpath += `M${X},${Y}`;
          else dpath += `L${X},${Y}`;
        });
        if (dpath) svg += `<path class="line" d="${dpath}" style="stroke:${series[i].color}"/>`;
      });
      // 끝점 값 라벨 (겹침 방지)
      const ends = sets.map((pts, i) => pts.length && { i, v: pts.at(-1)[1], yy: y(pts.at(-1)[1]) }).filter(Boolean).sort((a, b) => a.yy - b.yy);
      for (let k = 1; k < ends.length; k++) if (ends[k].yy - ends[k - 1].yy < 14) ends[k].yy = ends[k - 1].yy + 14;
      ends.forEach((e) => {
        svg += `<text class="endlabel" x="${W - M.r + 6}" y="${e.yy + 4}">${fmt(e.v, digits)}</text>`;
      });
      svg += `<g class="hover" style="display:none"><line class="crosshair" y1="${M.t}" y2="${H - M.b}"/>${series
        .map((s) => `<circle class="dot" r="4.5" style="fill:${s.color}"/>`)
        .join("")}</g>`;
      svg += `<rect x="${M.l}" y="0" width="${W - M.l - M.r}" height="${H}" fill="transparent"/></svg>`;
      box.innerHTML = svg;
      box.append(tip);

      const svgEl = box.querySelector("svg");
      const hover = svgEl.querySelector(".hover");
      const line = hover.querySelector("line");
      const dots = hover.querySelectorAll("circle");
      // 시리즈마다 날짜가 다를 수 있으므로 (예: 한·미 휴일 차이) 각자 가장 가까운 점을 찾는다
      const times = sets.map((pts) => pts.map((p) => +new Date(p[0])));
      const tol = Math.max(5, shown / 150) * 864e5;
      const iso = (t) => new Date(t).toISOString().slice(0, 10);

      function move(ev) {
        const rect = svgEl.getBoundingClientRect();
        const px = ((ev.touches ? ev.touches[0].clientX : ev.clientX) - rect.left) * (W / rect.width);
        const t = Math.min(t1, Math.max(t0, t0 + ((px - M.l) / (W - M.l - M.r)) * (t1 - t0)));
        let rows = "", topY = H, snap = null;
        series.forEach((s, i) => {
          const ts = times[i];
          let v = null, at = t;
          if (ts.length) {
            let lo = 0, hi = ts.length - 1;
            while (hi - lo > 1) { const mid = (lo + hi) >> 1; ts[mid] <= t ? (lo = mid) : (hi = mid); }
            if (s.step) {
              const k = ts[hi] <= t ? hi : lo;
              if (ts[k] <= t) v = sets[i][k][1];
            } else {
              const k = Math.abs(ts[lo] - t) <= Math.abs(ts[hi] - t) ? lo : hi;
              if (Math.abs(ts[k] - t) <= tol) { v = sets[i][k][1]; at = ts[k]; }
            }
          }
          if (snap == null && v != null) snap = at;
          if (v == null) { dots[i].style.display = "none"; return; }
          dots[i].style.display = "";
          dots[i].setAttribute("cy", y(v));
          topY = Math.min(topY, y(v));
          rows += `<div>${series.length > 1 ? `<i style="background:${s.color}"></i>` : ""}${s.name}: <b style="display:inline">${fmt(v, digits)}${s.unit}</b></div>`;
        });
        if (snap == null) return leave();
        const xx = x(iso(snap));
        dots.forEach((d) => d.setAttribute("cx", xx));
        hover.style.display = "";
        line.setAttribute("x1", xx); line.setAttribute("x2", xx);
        tip.innerHTML = `<b>${iso(snap)}</b>${rows}`;
        tip.style.display = "block";
        const scale = rect.width / W;
        tip.style.left = Math.min(Math.max(xx * scale, 90), rect.width - 90) + "px";
        tip.style.top = Math.max(topY * scale, 60) + "px";
      }
      function leave() { hover.style.display = "none"; tip.style.display = "none"; }
      svgEl.addEventListener("pointermove", move);
      svgEl.addEventListener("pointerleave", leave);
      svgEl.addEventListener("touchmove", move, { passive: true });
      svgEl.addEventListener("touchend", leave);
    }

    // 표 보기 (접근성) - 기준금리처럼 계단형이면 '변경 이력'
    const stepOnly = series.every((s) => s.step);
    const det = document.createElement("details");
    det.className = "table-view";
    det.innerHTML = `<summary>${stepOnly ? "금리 변경 이력 표로 보기" : "표로 보기 (최근 30개)"}</summary><div class="scroll"><table><thead><tr><th>날짜</th>${series
      .map((s) => `<th>${s.name}</th>`)
      .join("")}</tr></thead><tbody></tbody></table></div>`;
    root.append(det);
    det.addEventListener("toggle", () => {
      const valueAt = (s, d) => {
        if (!s.step) return new Map(s.points).get(d);
        const p = s.points.filter((q) => q[0] <= d).at(-1);
        return p && p[1];
      };
      const rows = stepOnly
        ? [...new Set(series.flatMap((s) => s.points.map((p) => p[0])))].sort().reverse().slice(0, 60)
        : series[0].points.slice(-30).map((p) => p[0]).reverse();
      det.querySelector("tbody").innerHTML = rows
        .map((d) => `<tr><td>${d}</td>${series.map((s) => `<td>${fmt(valueAt(s, d), digits)}</td>`).join("")}</tr>`)
        .join("");
    }, { once: true });

    draw();
    let rz;
    new ResizeObserver(() => { clearTimeout(rz); rz = setTimeout(draw, 120); }).observe(root);
  }

  function niceStep(raw) {
    const p = Math.pow(10, Math.floor(Math.log10(raw)));
    const n = raw / p;
    return (n < 1.5 ? 1 : n < 3 ? 2 : n < 7 ? 5 : 10) * p;
  }

  /* ---------- 암호화폐 (CoinGecko 공개 API, 브라우저에서 직접 호출) ---------- */
  const COINS = [
    ["bitcoin", "비트코인", "BTC"],
    ["ethereum", "이더리움", "ETH"],
    ["ripple", "리플", "XRP"],
    ["solana", "솔라나", "SOL"],
    ["dogecoin", "도지코인", "DOGE"],
  ];

  async function renderCrypto(table) {
    const tbody = table.querySelector("tbody");
    try {
      const ids = COINS.map((c) => c[0]).join(",");
      const r = await fetch(`https://api.coingecko.com/api/v3/simple/price?ids=${ids}&vs_currencies=krw,usd&include_24hr_change=true`);
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      tbody.innerHTML = COINS.map(([id, name, sym]) => {
        const c = d[id];
        if (!c) return "";
        const chg = c.krw_24h_change;
        const cls = chg > 0 ? "up" : chg < 0 ? "down" : "flat";
        return `<tr><td><b>${name}</b><br><span class="muted">${sym}</span></td>
          <td>${fmt(c.krw, c.krw < 1000 ? 1 : 0)}</td>
          <td>$${fmt(c.usd, c.usd < 10 ? 3 : 2)}</td>
          <td class="${cls}">${chg > 0 ? "+" : ""}${fmt(chg, 2)}%</td></tr>`;
      }).join("");
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="4" class="muted">시세를 불러오지 못했습니다. 잠시 후 새로고침해 주세요.</td></tr>`;
    }
  }

  /* ---------- TradingView 무료 위젯 (주가지수·원자재 실시간/지연 시세) ---------- */
  function mountTradingView(el) {
    const cfg = JSON.parse(el.querySelector("script[type='application/json']").textContent);
    const dark = matchMedia("(prefers-color-scheme: dark)").matches;
    Object.assign(cfg, { colorTheme: dark ? "dark" : "light", isTransparent: true, locale: "kr" });
    el.innerHTML = '<div class="tradingview-widget-container"><div class="tradingview-widget-container__widget"></div></div>';
    const s = document.createElement("script");
    s.src = `https://s3.tradingview.com/external-embedding/embed-widget-${el.dataset.tv}.js`;
    s.async = true;
    s.textContent = JSON.stringify(cfg);
    el.firstChild.append(s);
  }
  document.querySelectorAll("[data-tv]").forEach(mountTradingView);

  /* ---------- 시작 ---------- */
  const needsMacro = document.querySelector("[data-series-tile],[data-chart],[data-generated]");
  if (needsMacro) {
    loadMacro()
      .then((data) => {
        renderTiles(data);
        document.querySelectorAll("[data-chart]").forEach((el) => lineChart(el, data));
      })
      .catch(() => {
        document.querySelectorAll("[data-series-tile]").forEach((el) => (el.innerHTML = '<div class="muted">데이터를 불러오지 못했습니다.</div>'));
      });
  }
  document.querySelectorAll("table[data-crypto]").forEach(renderCrypto);
})();
