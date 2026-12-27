"""이 기기 브라우저 보관함(localStorage) + 이번 주 공부 도장판 컴포넌트.

회원가입·서버 DB 없이 사용자가 지금 쓰는 기기의 브라우저에만 최근 학습지(최대 12장)와
날짜별 공부 도장 기록을 안전하게 보관한다. 모든 텍스트는 DOM textContent로만 그린다.
"""
from __future__ import annotations

import hashlib
import json

from . import recovery
from .schema import QUESTION_TYPES, Worksheet


def make_entry(
    ws: Worksheet,
    theme,
    level: str,
    footer: str,
    answers: bool,
    form=None,
    decoration=None,
    *,
    warnings: list[str] | None = None,
    per_page: bool = True,
    manual: bool = False,
) -> dict:
    """브라우저 보관함에 저장할 메타데이터 + 복원용 스냅샷 dict를 만든다."""
    raw = recovery.snapshot(
        ws, theme, level, footer, answers, form, decoration,
        warnings=list(warnings or []), per_page=per_page, manual=manual,
    )
    # 대용량 그림(data URI)이 들어 있어 localStorage 한도를 넘길 수 있는 경우, 그림은 제외하고 본문만 보관한다.
    if len(raw) > 220_000:
        slim_ws = ws.model_copy(deep=True)
        for b in slim_ws.blocks:
            if b.image and len(b.image) > 8_000:
                b.image = ""
        raw = recovery.snapshot(
            slim_ws, theme, level, footer, answers, None, None,
            warnings=list(warnings or []), per_page=per_page, manual=manual,
        )
    first_body = next((b.body[:40] for b in ws.blocks if b.body), "")
    sig = hashlib.sha1(f"{ws.title}|{ws.subject}|{ws.unit}|{first_body}".encode("utf-8")).hexdigest()[:12]
    q_cnt = sum(1 for b in ws.blocks if b.type in QUESTION_TYPES)
    return {
        "id": sig,
        "title": (ws.title or "학습지")[:60],
        "subject": (ws.subject or "종합")[:20],
        "unit": (ws.unit or "")[:30],
        "qCount": q_cnt,
        "raw": raw,
    }


JS = """
export default function({ parentElement: root, data, setTriggerValue }) {
  const VAULT_KEY = "hanjang.vault.v1";
  const STAMP_KEY = "hanjang.stamps.v1";
  const PREF_KEY = "hanjang.vault.enabled.v1";
  const MAX_ITEMS = 12;

  function pad2(n) { return n < 10 ? "0" + n : String(n); }
  function dateKey(d) {
    return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
  }
  function shortTime(ts) {
    const d = new Date(ts || Date.now());
    return (d.getMonth() + 1) + "/" + d.getDate() + " " + pad2(d.getHours()) + ":" + pad2(d.getMinutes());
  }
  function getStore() {
    try {
      const s = window.localStorage;
      s.setItem("__hj_vprobe", "1");
      s.removeItem("__hj_vprobe");
      return s;
    } catch { return null; }
  }
  function readJSON(store, key, fallback) {
    try {
      const raw = store.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch { return fallback; }
  }
  function writeVault(store, list) {
    let arr = list.slice(0, MAX_ITEMS);
    while (arr.length >= 0) {
      try {
        store.setItem(VAULT_KEY, JSON.stringify(arr));
        return true;
      } catch {
        if (arr.length <= 1) return false;
        arr.pop();
      }
    }
    return false;
  }
  function isEnabled(store) {
    try { return store.getItem(PREF_KEY) !== "0"; } catch { return true; }
  }
  function setEnabled(store, on) {
    try { store.setItem(PREF_KEY, on ? "1" : "0"); } catch {}
  }

  function recordStamp(store, entryId) {
    const today = dateKey(new Date());
    const stamps = readJSON(store, STAMP_KEY, {});
    const day = stamps[today] && typeof stamps[today] === "object" ? stamps[today] : { ids: [] };
    const ids = Array.isArray(day.ids) ? day.ids : [];
    if (!ids.includes(entryId)) {
      ids.push(entryId);
      stamps[today] = { ids: ids.slice(-30), count: ids.length };
      // 최근 35일만 유지
      const keys = Object.keys(stamps).sort();
      while (keys.length > 35) { delete stamps[keys.shift()]; }
      try { store.setItem(STAMP_KEY, JSON.stringify(stamps)); } catch {}
    }
  }

  function getWeekDays() {
    const now = new Date();
    const dow = (now.getDay() + 6) % 7; // 월=0 .. 일=6
    const mon = new Date(now.getFullYear(), now.getMonth(), now.getDate() - dow);
    const labels = ["월", "화", "수", "목", "금", "토", "일"];
    const out = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(mon.getFullYear(), mon.getMonth(), mon.getDate() + i);
      out.push({ label: labels[i], key: dateKey(d), isToday: i === dow });
    }
    return out;
  }

  const store = getStore();
  root.replaceChildren();
  const hostWrap = document.createElement("div");
  hostWrap.style.cssText = 'font-family:"Pretendard","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;color:#1c2434;';
  root.append(hostWrap);

  if (!store) {
    if (data && data.mode === "home") {
      const p = document.createElement("div");
      p.style.cssText = "font-size:13px;color:#64748b;padding:4px 0;";
      p.textContent = "이 브라우저에서는 로컬 저장소가 막혀 있어 보관함을 쓸 수 없어요. 파일 내려받기로 저장해 주세요.";
      hostWrap.append(p);
    }
    return;
  }

  // ===== 저장 모드 (완성 화면) =====
  if (data && data.mode === "save") {
    const enabled = isEnabled(store);
    const entry = data.entry;
    let savedCount = readJSON(store, VAULT_KEY, []).length;
    if (enabled && entry && entry.raw && entry.id) {
      let list = readJSON(store, VAULT_KEY, []);
      if (!Array.isArray(list)) list = [];
      const idx = list.findIndex(x => x && x.id === entry.id);
      const item = {
        id: entry.id,
        title: entry.title || "학습지",
        subject: entry.subject || "",
        unit: entry.unit || "",
        qCount: entry.qCount || 0,
        savedAt: Date.now(),
        raw: entry.raw,
      };
      if (idx >= 0) list.splice(idx, 1);
      list.unshift(item);
      writeVault(store, list);
      recordStamp(store, entry.id);
      savedCount = readJSON(store, VAULT_KEY, []).length;
    }

    const row = document.createElement("div");
    row.style.cssText = "display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:12.5px;color:#475569;padding:2px 0;";
    const txt = document.createElement("span");
    txt.textContent = enabled
      ? "📚 이 기기 보관함에 자동 저장했어요 (보관 중 " + savedCount + "장 · 처음 화면에서 언제든 다시 열기)"
      : "📚 이 기기 자동 보관이 꺼져 있어요 (공용 PC 모드)";
    row.append(txt);

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.textContent = enabled ? "자동 보관 끄기" : "자동 보관 켜기";
    toggleBtn.style.cssText = "cursor:pointer;font-size:12px;padding:3px 9px;border-radius:7px;border:1px solid #cbd5e1;background:#fff;color:#334155;";
    toggleBtn.onclick = () => {
      setEnabled(store, !enabled);
      setTriggerValue("pref", (!enabled ? "on:" : "off:") + Date.now());
    };
    row.append(toggleBtn);
    hostWrap.append(row);
    return;
  }

  // ===== 홈 화면 보관함 + 이번 주 공부 도장판 =====
  function renderHome() {
    hostWrap.replaceChildren();
    const enabled = isEnabled(store);
    const list = readJSON(store, VAULT_KEY, []);
    const stamps = readJSON(store, STAMP_KEY, {});
    const week = getWeekDays();
    let weekTotal = 0;
    week.forEach(w => {
      const d = stamps[w.key];
      w.count = d && typeof d === "object" ? (d.count || (Array.isArray(d.ids) ? d.ids.length : 0)) : 0;
      weekTotal += w.count;
    });

    // 1) 이번 주 공부 도장판
    const stampBox = document.createElement("div");
    stampBox.style.cssText = "background:#f8fbff;border:1.5px solid #d8e5fa;border-radius:12px;padding:10px 12px;margin-bottom:10px;";
    const sHead = document.createElement("div");
    sHead.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;flex-wrap:wrap;";
    const sTitle = document.createElement("strong");
    sTitle.style.cssText = "font-size:13.5px;color:#163b85;";
    sTitle.textContent = "🗓️ 이번 주 공부 도장판";
    const sBadge = document.createElement("span");
    sBadge.style.cssText = "font-size:12px;font-weight:700;padding:2px 9px;border-radius:999px;background:#e5efff;color:#1d5fd6;";
    sBadge.textContent = weekTotal > 0 ? "이번 주 " + weekTotal + "장 완료! 🌟" : "오늘 첫 도장을 찍어 볼까요?";
    sHead.append(sTitle, sBadge);
    stampBox.append(sHead);

    const grid = document.createElement("div");
    grid.style.cssText = "display:grid;grid-template-columns:repeat(7,1fr);gap:6px;";
    week.forEach(w => {
      const cell = document.createElement("div");
      const active = w.count > 0;
      cell.style.cssText =
        "text-align:center;padding:6px 2px;border-radius:10px;border:1.5px " +
        (active ? "solid #f59e0b;background:#fffbeb;" : (w.isToday ? "dashed #1d5fd6;background:#fff;" : "dashed #cbd5e1;background:#fff;"));
      const dl = document.createElement("div");
      dl.style.cssText = "font-size:11.5px;font-weight:700;color:" + (w.isToday ? "#1d5fd6" : "#64748b") + ";";
      dl.textContent = w.label + (w.isToday ? "·오늘" : "");
      const ic = document.createElement("div");
      ic.style.cssText = "font-size:17px;line-height:1.4;margin-top:2px;";
      ic.textContent = active ? "⭐" : "○";
      const cn = document.createElement("div");
      cn.style.cssText = "font-size:11px;color:" + (active ? "#b45309;font-weight:700;" : "#94a3b8;");
      cn.textContent = active ? w.count + "장" : "-";
      cell.append(dl, ic, cn);
      grid.append(cell);
    });
    stampBox.append(grid);
    hostWrap.append(stampBox);

    // 2) 보관된 학습지 목록
    const vHead = document.createElement("div");
    vHead.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:8px;margin:8px 0 6px;flex-wrap:wrap;";
    const vTitle = document.createElement("strong");
    vTitle.style.cssText = "font-size:13.5px;color:#1c2434;";
    vTitle.textContent = "📚 이 기기 학습지 보관함 (" + (Array.isArray(list) ? list.length : 0) + "/" + MAX_ITEMS + ")";
    const vCtrls = document.createElement("div");
    vCtrls.style.cssText = "display:flex;gap:6px;align-items:center;";

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.textContent = enabled ? "자동 보관 켜짐" : "자동 보관 꺼짐";
    toggleBtn.style.cssText = "cursor:pointer;font-size:11.5px;padding:3px 8px;border-radius:7px;border:1px solid #cbd5e1;background:" + (enabled ? "#ecfdf3;color:#15803d;border-color:#86efac;" : "#f8fafc;color:#64748b;");
    toggleBtn.onclick = () => {
      setEnabled(store, !enabled);
      renderHome();
    };
    vCtrls.append(toggleBtn);

    if (Array.isArray(list) && list.length > 0) {
      const clearBtn = document.createElement("button");
      clearBtn.type = "button";
      clearBtn.textContent = "비우기";
      clearBtn.style.cssText = "cursor:pointer;font-size:11.5px;padding:3px 8px;border-radius:7px;border:1px solid #fecaca;background:#fff;color:#dc2626;";
      clearBtn.onclick = () => {
        try { store.removeItem(VAULT_KEY); } catch {}
        renderHome();
      };
      vCtrls.append(clearBtn);
    }
    vHead.append(vTitle, vCtrls);
    hostWrap.append(vHead);

    if (!Array.isArray(list) || list.length === 0) {
      const empty = document.createElement("div");
      empty.style.cssText = "font-size:12.5px;color:#64748b;padding:10px 12px;border:1px dashed #cbd5e1;border-radius:10px;background:#fafcff;";
      empty.textContent = "아직 보관된 학습지가 없어요. 학습지를 만들면 자동으로 여기에 쌓여 다음에도 한 번에 열 수 있어요.";
      hostWrap.append(empty);
    } else {
      const ul = document.createElement("div");
      ul.style.cssText = "display:flex;flex-direction:column;gap:6px;max-height:240px;overflow-y:auto;padding-right:2px;";
      list.forEach(item => {
        const row = document.createElement("div");
        row.style.cssText = "display:flex;align-items:center;gap:8px;padding:7px 10px;border:1px solid #e2e8f0;border-radius:10px;background:#fff;";
        const meta = document.createElement("div");
        meta.style.cssText = "flex:1;min-width:0;";
        const t = document.createElement("div");
        t.style.cssText = "font-size:13px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#0f172a;";
        t.textContent = item.title || "학습지";
        const sub = document.createElement("div");
        sub.style.cssText = "font-size:11.5px;color:#64748b;";
        const parts = [];
        if (item.subject) parts.push(item.subject);
        if (item.qCount) parts.push(item.qCount + "문제");
        parts.push(shortTime(item.savedAt));
        sub.textContent = parts.join(" · ");
        meta.append(t, sub);

        const openBtn = document.createElement("button");
        openBtn.type = "button";
        openBtn.textContent = "열기";
        openBtn.style.cssText = "cursor:pointer;font-size:12px;font-weight:700;padding:4px 10px;border-radius:8px;border:1px solid #1d5fd6;background:#1d5fd6;color:#fff;flex:none;";
        openBtn.onclick = () => setTriggerValue("open", item.raw);

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.textContent = "×";
        delBtn.title = "보관함에서 지우기";
        delBtn.style.cssText = "cursor:pointer;font-size:14px;line-height:1;padding:4px 7px;border-radius:8px;border:1px solid #e2e8f0;background:#fff;color:#64748b;flex:none;";
        delBtn.onclick = () => {
          const cur = readJSON(store, VAULT_KEY, []).filter(x => x && x.id !== item.id);
          writeVault(store, cur);
          renderHome();
        };
        row.append(meta, openBtn, delBtn);
        ul.append(row);
      });
      hostWrap.append(ul);
    }

    const note = document.createElement("div");
    note.style.cssText = "font-size:11.5px;color:#64748b;margin-top:7px;";
    note.textContent = "로그인 없이 지금 브라우저에만 보관돼요(최대 " + MAX_ITEMS + "장 · 다른 기기와는 연동되지 않아요).";
    hostWrap.append(note);
  }

  renderHome();
}
"""
