"""같은 탭의 마지막 완성본 한 장. 편집 파일에 담기는 값과 확인 경고만 사용한다."""

import json

from . import saved


def snapshot(ws, theme, level, footer, answers, form=None, decoration=None, *, warnings, per_page, manual=False):
    doc = json.loads(saved.pack(ws, theme, level, footer, answers, form, decoration))
    doc["warnings"] = list(warnings)
    doc["per_page"] = per_page
    doc["manual"] = manual
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":"))


def restore(raw: str):
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get("app") != "hanjang" or "worksheet" not in doc:
        raise ValueError
    warnings = doc.get("warnings", [])
    if not isinstance(warnings, list) or not all(isinstance(w, str) for w in warnings):
        raise ValueError
    result = saved.unpack("recovery.json", raw.encode())
    if result.newer:
        raise ValueError
    return result, warnings, doc.get("per_page") is not False, doc.get("manual") is True


# 복구 버튼을 눌러야만 브라우저에서 앱으로 내용을 돌려준다.
JS = """
export default function({parentElement: root, data, setTriggerValue}) {
  const key = 'hanjang.sheet.v1';
  root.replaceChildren();
  const message = document.createElement('span');
  message.style.fontSize = '0.9rem';
  root.append(message);
  function button(label, action) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.style.cssText = 'cursor:pointer;margin:4px;padding:5px 10px;border-radius:8px;border:1px solid #aaa;background:transparent;color:inherit';
    b.onclick = action;
    root.append(b);
  }
  try {
    const store = window.sessionStorage;
    if (data.sheet) {
      if (store.getItem(key) !== data.sheet) store.setItem(key, data.sheet);
      message.textContent = '이 탭에 임시 저장했어요. 새로고침 후 처음 화면에서 이어 할 수 있어요.';
    } else if (store.getItem(key)) {
      message.textContent = '이 탭에 임시 저장한 학습지가 있어요.';
      button('이어서 고치기', () => setTriggerValue('open', store.getItem(key)));
    } else return;
    button('임시본 지우기', () => {
      try {
        store.removeItem(key);
        root.replaceChildren('임시본을 지웠어요. 새 학습지를 열면 다시 저장해요.');
        setTriggerValue('cleared', true);
      } catch { message.textContent = '임시본을 지우지 못했어요.'; }
    });
  } catch {
    message.textContent = '임시 저장소를 쓸 수 없거나 용량이 부족해요. 최신 내용을 파일로 받아 두세요.';
  }
}
"""
