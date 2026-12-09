(() => {
  const state = {
    schema: null,
    customPresets: [],
    status: null,
    values: {},
    savedSnapshot: {},
    logs: null,
    activeView: "tune",
    activeCategory: "aim",
    searchQuery: "",
    activePreset: "balanced",
    activeAssetGroup: "全部",
    assetQuery: "",
  };

  const els = {
    navTabs: document.querySelectorAll(".nav-tab"),
    views: document.querySelectorAll(".view"),
    saveBtn: document.getElementById("saveBtn"),
    dirtyHint: document.getElementById("dirtyHint"),
    installSummary: document.getElementById("installSummary"),
    presetGroup: document.getElementById("presetGroup"),
    presetSubtitle: document.getElementById("presetSubtitle"),
    chatCmdPreview: document.getElementById("chatCmdPreview"),
    openSavePresetBtn: document.getElementById("openSavePresetBtn"),
    savePresetDrawer: document.getElementById("savePresetDrawer"),
    customPresetName: document.getElementById("customPresetName"),
    customPresetSub: document.getElementById("customPresetSub"),
    confirmSavePresetBtn: document.getElementById("confirmSavePresetBtn"),
    cancelSavePresetBtn: document.getElementById("cancelSavePresetBtn"),
    categoryTabs: document.getElementById("categoryTabs"),
    catTitle: document.getElementById("catTitle"),
    catDesc: document.getElementById("catDesc"),
    paramSearch: document.getElementById("paramSearch"),
    paramList: document.getElementById("paramList"),
    svgRings: document.getElementById("svgRings"),
    svgSectors: document.getElementById("svgSectors"),
    svgOrigin: document.getElementById("svgOrigin"),
    radarReadout: document.getElementById("radarReadout"),
    assetGroupTabs: document.getElementById("assetGroupTabs"),
    assetSearch: document.getElementById("assetSearch"),
    assetsBody: document.getElementById("assetsBody"),
    logDirText: document.getElementById("logDirText"),
    logsBody: document.getElementById("logsBody"),
    refreshLogsBtn: document.getElementById("refreshLogsBtn"),
    targetDirInput: document.getElementById("targetDirInput"),
    applyPathBtn: document.getElementById("applyPathBtn"),
    deployHeadline: document.getElementById("deployHeadline"),
    deploySubline: document.getElementById("deploySubline"),
    installBtn: document.getElementById("installBtn"),
    uninstallBtn: document.getElementById("uninstallBtn"),
    filesBody: document.getElementById("filesBody"),
    toast: document.getElementById("toast"),
  };

  let toastTimer = null;
  function showToast(msg) {
    els.toast.textContent = msg;
    els.toast.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => els.toast.classList.remove("is-visible"), 2800);
  }

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await res.json();
    if (!res.ok && data.error) {
      throw new Error(data.error);
    }
    return data;
  }

  function allPresets() {
    return [...(state.schema ? state.schema.presets : []), ...state.customPresets];
  }

  function isDirty() {
    if (!state.schema) return false;
    return state.schema.params.some((p) => {
      const a = state.values[p.key];
      const b = state.savedSnapshot[p.key];
      if (p.type === "number") return Math.abs(Number(a) - Number(b)) > 1e-4;
      return a !== b;
    });
  }

  function detectPreset() {
    if (!state.schema) return "custom";
    const list = allPresets();
    const matches = (preset) =>
      state.schema.params.every((p) => {
        const cur = state.values[p.key];
        const target = preset.values[p.key];
        if (target === undefined) return false;
        if (p.type === "number") return Math.abs(Number(cur) - Number(target)) < 1e-4;
        return cur === target;
      });
    // Prefer keeping the currently selected preset highlighted if values still match it (e.g. a newly saved custom preset).
    const currentObj = list.find((p) => p.id === state.activePreset);
    if (currentObj && matches(currentObj)) return currentObj.id;
    for (const preset of list) {
      if (matches(preset)) return preset.id;
    }
    return "custom";
  }

  function formatVal(param, val) {
    if (param.type === "boolean") return val ? "开启" : "关闭";
    if (param.type === "string") return val || "无";
    const num = Number(val);
    const digits = param.step && param.step < 1 ? (String(param.step).split(".")[1] || "").length : 0;
    const text = num.toFixed(digits);
    return param.unit ? `${text} ${param.unit}` : text;
  }

  function updateDirtyBar() {
    state.activePreset = detectPreset();
    const dirty = isDirty();
    els.dirtyHint.textContent = dirty ? "有未保存的改动" : "";
    els.saveBtn.disabled = !state.status || !state.status.found;

    const presetObj = allPresets().find((p) => p.id === state.activePreset);
    els.presetSubtitle.textContent = presetObj
      ? presetObj.subtitle
      : "当前为自定义参数组合，保存后将写入插件 data\\settings.txt。";
    const isBuiltIn = state.schema.presets.some((p) => p.id === state.activePreset);
    els.chatCmdPreview.textContent = isBuiltIn ? `!bots preset ${state.activePreset}` : "!bots tune";

    els.presetGroup.querySelectorAll(".preset-option").forEach((btn) => {
      btn.setAttribute("aria-checked", String(btn.dataset.preset === state.activePreset));
    });
  }

  function renderPresets() {
    els.presetGroup.innerHTML = "";
    allPresets().forEach((p) => {
      const wrap = document.createElement("span");
      wrap.className = "preset-item";

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset-option";
      btn.role = "radio";
      btn.dataset.preset = p.id;
      btn.textContent = p.name;
      btn.setAttribute("aria-checked", String(p.id === state.activePreset));
      btn.addEventListener("click", () => {
        state.activePreset = p.id;
        Object.assign(state.values, p.values);
        updateDirtyBar();
        renderParams();
        renderRadar();
        renderAssets();
      });
      wrap.appendChild(btn);

      if (p.custom) {
        const del = document.createElement("button");
        del.type = "button";
        del.className = "preset-del";
        del.title = `删除自定义预设「${p.name}」`;
        del.setAttribute("aria-label", `删除自定义预设 ${p.name}`);
        del.textContent = "×";
        del.addEventListener("click", async (e) => {
          e.stopPropagation();
          try {
            const res = await api(`/api/presets?id=${encodeURIComponent(p.id)}`, { method: "DELETE" });
            state.customPresets = res.custom_presets || [];
      if (res.preset && res.preset.id) {
        state.activePreset = res.preset.id;
      }
            renderPresets();
            updateDirtyBar();
            showToast(`已删除预设「${p.name}」`);
          } catch (err) {
            showToast(`删除失败：${err.message}`);
          }
        });
        wrap.appendChild(del);
      }

      els.presetGroup.appendChild(wrap);
    });
  }

  function renderCategoryTabs() {
    els.categoryTabs.innerHTML = "";
    state.schema.categories.forEach((c) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.role = "tab";
      btn.className = `cat-tab${c.id === state.activeCategory ? " is-active" : ""}`;
      btn.dataset.label = c.title;
      btn.textContent = c.title;
      btn.setAttribute("aria-selected", String(c.id === state.activeCategory));
      btn.addEventListener("click", () => {
        state.activeCategory = c.id;
        state.searchQuery = "";
        els.paramSearch.value = "";
        renderCategoryTabs();
        renderParams();
      });
      els.categoryTabs.appendChild(btn);
    });
  }

  function parseCsvSet(str) {
    return new Set(
      String(str || "")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
    );
  }

  function isTokenBanned(targetKey, shortToken, fullToken) {
    const tokens = parseCsvSet(state.values[targetKey]);
    const lowerShort = shortToken.toLowerCase();
    const lowerFull = (fullToken || "").toLowerCase();
    for (const t of tokens) {
      const lt = t.toLowerCase();
      if (lt === lowerShort || lt === lowerFull || (lowerFull && lowerFull.includes(lt))) {
        return true;
      }
    }
    return false;
  }

  function toggleBanToken(targetKey, token, enable) {
    const set = parseCsvSet(state.values[targetKey]);
    const lt = token.toLowerCase();
    if (enable) {
      let exists = false;
      for (const existing of set) {
        if (existing.toLowerCase() === lt) exists = true;
      }
      if (!exists) set.add(token);
    } else {
      for (const existing of [...set]) {
        const le = existing.toLowerCase();
        if (le === lt || lt.includes(le) || le.includes(lt)) {
          set.delete(existing);
        }
      }
    }
    state.values[targetKey] = [...set].join(",");
    updateDirtyBar();
  }

  function renderParams() {
    const query = state.searchQuery.trim().toLowerCase();
    const cat = state.schema.categories.find((c) => c.id === state.activeCategory);
    if (query) {
      els.catTitle.textContent = `筛选结果：${state.searchQuery.trim()}`;
      els.catDesc.textContent = "跨全部分类匹配参数名称与说明。";
    } else if (cat) {
      els.catTitle.textContent = cat.title;
      els.catDesc.textContent = cat.desc;
    }

    const list = state.schema.params.filter((p) => {
      if (query) {
        return (
          p.label.toLowerCase().includes(query) ||
          p.key.toLowerCase().includes(query) ||
          p.desc.toLowerCase().includes(query)
        );
      }
      return p.cat === state.activeCategory;
    });

    els.paramList.innerHTML = "";
    if (!list.length) {
      const empty = document.createElement("div");
      empty.className = "empty-row";
      empty.textContent = "没有匹配的参数项。";
      els.paramList.appendChild(empty);
      return;
    }

    list.forEach((param) => {
      const cur = state.values[param.key];
      const differsFromVanilla =
        param.type === "number"
          ? Math.abs(Number(cur) - Number(param.vanilla)) > 1e-4
          : cur !== param.vanilla;

      const row = document.createElement("div");
      row.className = `param-row${param.type === "string" ? " is-full" : ""}${differsFromVanilla ? " is-modified" : ""}`;

      const info = document.createElement("div");
      info.className = "param-info";
      info.innerHTML = `
        <p class="param-name">${param.label}<span class="param-key">${param.key}</span></p>
        <p class="param-desc">${param.desc}</p>
      `;

      const ctrl = document.createElement("div");
      ctrl.className = "param-control";

      if (param.type === "number") {
        const rangeRow = document.createElement("div");
        rangeRow.className = "range-row";

        const input = document.createElement("input");
        input.type = "range";
        input.className = "range-input";
        input.min = param.min;
        input.max = param.max;
        input.step = param.step;
        input.value = cur;
        input.setAttribute("aria-label", param.label);

        const readout = document.createElement("span");
        readout.className = "num-readout";
        readout.textContent = formatVal(param, cur);

        const compare = document.createElement("span");
        compare.className = "vanilla-compare";
        compare.textContent = `原版 ${formatVal(param, param.vanilla)}`;

        input.addEventListener("input", () => {
          const val = Number(input.value);
          state.values[param.key] = val;
          readout.textContent = formatVal(param, val);
          row.classList.toggle("is-modified", Math.abs(val - Number(param.vanilla)) > 1e-4);
          updateDirtyBar();
          renderRadar();
        });

        rangeRow.appendChild(input);
        rangeRow.appendChild(readout);
        ctrl.appendChild(rangeRow);
        ctrl.appendChild(compare);
      } else if (param.type === "boolean") {
        const label = document.createElement("label");
        label.className = "switch";

        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = Boolean(cur);

        const track = document.createElement("span");
        track.className = "switch-track";

        const text = document.createElement("span");
        text.className = "switch-label";
        text.textContent = cur ? "开启" : "关闭";

        cb.addEventListener("change", () => {
          state.values[param.key] = cb.checked;
          text.textContent = cb.checked ? "开启" : "关闭";
          row.classList.toggle("is-modified", cb.checked !== param.vanilla);
          updateDirtyBar();
          renderRadar();
        });

        label.appendChild(cb);
        label.appendChild(track);
        label.appendChild(text);
        ctrl.appendChild(label);

        const compare = document.createElement("span");
        compare.className = "vanilla-compare";
        compare.textContent = `原版 ${param.vanilla ? "开启" : "关闭"}`;
        ctrl.appendChild(compare);
      } else if (param.type === "string") {
        const input = document.createElement("input");
        input.type = "text";
        input.className = "text-input";
        input.value = String(cur || "");
        input.placeholder =
          param.key === "BannedWeapons"
            ? "例如 Nambu_Type_2A,ZH29,Boys"
            : "例如 LungeMine,AntiTank_Mine,Piat";

        const quickList =
          param.key === "BannedGadgets"
            ? state.schema.quickGadgetBans
            : param.key === "BannedWeapons"
              ? state.schema.quickWeaponBans
              : [];

        const toggleWrap = document.createElement("div");
        toggleWrap.className = "quick-ban-grid";

        const syncQuickChecks = () => {
          const tokens = parseCsvSet(state.values[param.key]);
          const lowerSet = new Set([...tokens].map((t) => t.toLowerCase()));
          toggleWrap.querySelectorAll(".ban-toggle").forEach((lbl) => {
            const checked = lowerSet.has(lbl.dataset.token.toLowerCase());
            lbl.classList.toggle("is-checked", checked);
            lbl.querySelector("input").checked = checked;
          });
        };

        input.addEventListener("input", () => {
          state.values[param.key] = input.value;
          row.classList.toggle("is-modified", input.value.trim() !== "");
          syncQuickChecks();
          updateDirtyBar();
          renderAssets();
        });

        quickList.forEach((item) => {
          const lbl = document.createElement("label");
          lbl.className = "ban-toggle";
          lbl.dataset.token = item.token;

          const cb = document.createElement("input");
          cb.type = "checkbox";

          const span = document.createElement("span");
          span.textContent = item.label;

          cb.addEventListener("change", () => {
            toggleBanToken(param.key, item.token, cb.checked);
            input.value = state.values[param.key];
            row.classList.toggle("is-modified", input.value !== "");
            syncQuickChecks();
            renderAssets();
          });

          lbl.appendChild(cb);
          lbl.appendChild(span);
          toggleWrap.appendChild(lbl);
        });

        ctrl.appendChild(input);
        if (quickList.length) {
          ctrl.appendChild(toggleWrap);
          syncQuickChecks();
        }
        if (param.key === "BannedWeapons" || param.key === "BannedGadgets") {
          const jump = document.createElement("button");
          jump.type = "button";
          jump.className = "btn-link";
          jump.style.alignSelf = "flex-start";
          jump.textContent = "打开完整中英文资产对照表查询并一键禁用";
          jump.addEventListener("click", () => switchView("assets"));
          ctrl.appendChild(jump);
        }
      }

      row.appendChild(info);
      row.appendChild(ctrl);
      els.paramList.appendChild(row);
    });
  }

  // Asset catalog tab
  function renderAssetGroupTabs() {
    const groups = ["全部", ...new Set((state.schema.assetCatalog || []).map((a) => a.group))];
    els.assetGroupTabs.innerHTML = "";
    groups.forEach((g) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.role = "tab";
      btn.className = `cat-tab${g === state.activeAssetGroup ? " is-active" : ""}`;
      btn.dataset.label = g;
      btn.textContent = g;
      btn.setAttribute("aria-selected", String(g === state.activeAssetGroup));
      btn.addEventListener("click", () => {
        state.activeAssetGroup = g;
        renderAssetGroupTabs();
        renderAssets();
      });
      els.assetGroupTabs.appendChild(btn);
    });
  }

  function renderAssets() {
    if (!state.schema || !state.schema.assetCatalog) return;
    const q = state.assetQuery.trim().toLowerCase();
    const list = state.schema.assetCatalog.filter((item) => {
      if (state.activeAssetGroup !== "全部" && item.group !== state.activeAssetGroup) {
        return false;
      }
      if (!q) return true;
      return (
        item.cn.toLowerCase().includes(q) ||
        item.token.toLowerCase().includes(q) ||
        item.short.toLowerCase().includes(q) ||
        item.group.toLowerCase().includes(q)
      );
    });

    els.assetsBody.innerHTML = "";
    if (!list.length) {
      els.assetsBody.innerHTML = `<tr><td colspan="5" class="empty-row">没有匹配的武器或道具资产。</td></tr>`;
      return;
    }

    list.forEach((item) => {
      const banned = isTokenBanned(item.target, item.short, item.token);
      const tr = document.createElement("tr");
      if (banned) tr.className = "is-banned-row";

      tr.innerHTML = `
        <td>${item.cn}</td>
        <td class="asset-token">${item.token}</td>
        <td class="asset-short">${item.short}</td>
        <td class="hash-cell">${item.group} / ${item.slot}</td>
        <td class="num"></td>
      `;

      const switchLbl = document.createElement("label");
      switchLbl.className = "switch";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = banned;
      cb.setAttribute("aria-label", `禁止 AI 使用 ${item.cn}`);
      const track = document.createElement("span");
      track.className = "switch-track";
      const txt = document.createElement("span");
      txt.className = "switch-label";
      txt.textContent = banned ? "已禁" : "允许";

      cb.addEventListener("change", () => {
        toggleBanToken(item.target, item.short, cb.checked);
        txt.textContent = cb.checked ? "已禁" : "允许";
        tr.classList.toggle("is-banned-row", cb.checked);
        renderParams();
      });

      switchLbl.appendChild(cb);
      switchLbl.appendChild(track);
      switchLbl.appendChild(txt);
      tr.lastElementChild.appendChild(switchLbl);
      els.assetsBody.appendChild(tr);
    });
  }

  // Interactive SVG tactical range & cone diagram (150m full scale)
  function sectorPath(cx, cy, r, deg) {
    if (r <= 0.5) return "";
    if (deg >= 359) {
      return `M ${cx} ${cy - r} A ${r} ${r} 0 1 1 ${cx - 0.01} ${cy - r} Z`;
    }
    const half = (deg * Math.PI) / 360;
    const x1 = cx - r * Math.sin(half);
    const y1 = cy - r * Math.cos(half);
    const x2 = cx + r * Math.sin(half);
    const y2 = cy - r * Math.cos(half);
    const large = deg > 180 ? 1 : 0;
    return `M ${cx} ${cy} L ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r.toFixed(1)} ${r.toFixed(1)} 0 ${large} 1 ${x2.toFixed(1)} ${y2.toFixed(1)} Z`;
  }

  function renderRadar() {
    const cx = 180;
    const cy = 228;
    const maxMetres = 150;
    const pxPerM = 1.32;
    const rOf = (m) => Math.min(maxMetres, Math.max(0, Number(m) || 0)) * pxPerM;

    const engageR = rOf(state.values.EngageRange);
    const attackerR = rOf(state.values.AttackerRange);
    const proneR = rOf(state.values.ProneMaxSpotRange);
    const rocketR = rOf(state.values.ATRocketMaxRange);
    const huntR = rOf(state.values.ATHuntRange);
    const viewDeg = Number(state.values.ViewConeDeg) || 120;
    const atDeg = Number(state.values.ATViewConeDeg) || 360;
    const aimScale = Number(state.values.AimErrorScale) || 1;
    const farScale = Number(state.values.FarAimErrorMax) || 1;

    els.svgRings.innerHTML = [50, 100, 150]
      .map((m) => {
        const r = rOf(m);
        return `<circle cx="${cx}" cy="${cy}" r="${r.toFixed(1)}" fill="none" stroke="rgba(20,26,29,0.16)" stroke-width="1" stroke-dasharray="3 4" />`;
      })
      .join("");

    const spreadDeg = Math.min(24, Math.max(1.8, aimScale * farScale * 1.4));
    els.svgSectors.innerHTML = [
      `<circle cx="${cx}" cy="${cy}" r="${attackerR.toFixed(1)}" fill="none" stroke="rgba(27,92,122,0.34)" stroke-width="1.2" stroke-dasharray="6 4" />`,
      `<path d="${sectorPath(cx, cy, engageR, viewDeg)}" fill="rgba(27,92,122,0.16)" stroke="#1b5c7a" stroke-width="1.5" />`,
      proneR < engageR
        ? `<path d="${sectorPath(cx, cy, proneR, viewDeg)}" fill="rgba(36,106,71,0.14)" stroke="#246a47" stroke-width="1.2" stroke-dasharray="3 2" />`
        : "",
      huntR > 0
        ? `<circle cx="${cx}" cy="${cy}" r="${huntR.toFixed(1)}" fill="none" stroke="rgba(191,63,29,0.38)" stroke-width="1.2" stroke-dasharray="2 4" />`
        : "",
      rocketR > 0
        ? `<path d="${sectorPath(cx, cy, rocketR, atDeg)}" fill="rgba(191,63,29,0.16)" stroke="#bf3f1d" stroke-width="1.6" />`
        : "",
      `<path d="${sectorPath(cx, cy, engageR, spreadDeg)}" fill="rgba(191,63,29,0.22)" stroke="none" />`,
    ].join("");

    const ringLabels = [50, 100, 150]
      .map((m) => {
        const r = rOf(m);
        const lx = cx + r * 0.72;
        const ly = cy - r * 0.72;
        return `<text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" font-size="11" font-weight="500" fill="#4b585f" paint-order="stroke" stroke="#f3f5f3" stroke-width="3" font-family="IBM Plex Sans, sans-serif">${m}m</text>`;
      })
      .join("");
    els.svgOrigin.innerHTML = `
      <line x1="${cx}" y1="${cy}" x2="${cx}" y2="${(cy - engageR).toFixed(1)}" stroke="rgba(20,26,29,0.28)" stroke-width="1" />
      <polygon points="${cx},${cy - 8} ${cx - 5.5},${cy + 5} ${cx + 5.5},${cy + 5}" fill="#141a1d" />
      ${ringLabels}
    `;

    const items = [
      { swatch: "#1b5c7a", label: "步兵索敌视野", val: `${state.values.EngageRange} m / ${state.values.ViewConeDeg}°` },
      { swatch: "#bf3f1d", label: "火箭筒交战区", val: state.values.ATRocketMaxRange > 0 ? `${state.values.ATRocketMaxRange} m / ${state.values.ATViewConeDeg}°` : "已禁用" },
      { swatch: "#246a47", label: "趴下静默显形", val: `${state.values.ProneMaxSpotRange} m 以内` },
      { swatch: "#6b7980", label: "单坦并发上限", val: state.values.ATMaxAttackersPerTank > 0 ? `最多 ${state.values.ATMaxAttackersPerTank} 人` : "无限制" },
    ];
    els.radarReadout.innerHTML = items
      .map(
        (it) => `
        <div class="legend-item">
          <dt><span class="legend-swatch" style="background:${it.swatch}"></span>${it.label}</dt>
          <dd>${it.val}</dd>
        </div>`
      )
      .join("");
  }

  function renderLogs() {
    if (!state.logs || !state.logs.found) {
      els.logDirText.textContent = `未找到日志目录：${state.logs ? state.logs.log_dir : "%APPDATA%\\TONGA\\logs"}`;
      els.logsBody.innerHTML = `<tr><td colspan="10" class="empty-row">尚未检测到 TONGA 对局日志。</td></tr>`;
      return;
    }
    els.logDirText.textContent = `日志来源：${state.logs.log_dir}`;
    if (!state.logs.rounds.length) {
      els.logsBody.innerHTML = `<tr><td colspan="10" class="empty-row">日志目录暂无 *-TONGA.log 文件。</td></tr>`;
      return;
    }
    els.logsBody.innerHTML = state.logs.rounds
      .map((r) => {
        const hitStr = r.shots > 0 ? `${r.hits}/${r.shots} (${r.hit_pct.toFixed(1)}%)` : "无射击记录";
        const b40 = r.buckets ? r.buckets["40to80"] : "-";
        const b80 = r.buckets ? r.buckets.over80 : "-";
        return `
          <tr>
            <td>${r.file}</td>
            <td>${r.modified}</td>
            <td>${r.preset}</td>
            <td class="num">${hitStr}</td>
            <td class="num">${b40}</td>
            <td class="num">${b80}</td>
            <td class="num">${r.rockets}</td>
            <td class="num">${r.lunges}</td>
            <td class="num">${r.armour_hits}</td>
            <td class="num">${r.at_capped}</td>
          </tr>
        `;
      })
      .join("");
  }

  const STATE_LABELS = {
    installed: { title: "补丁已安装并生效", cls: "status-ok" },
    vanilla: { title: "当前为原版 Tonga-Bots（未安装补丁）", cls: "status-warn" },
    ready_to_install: { title: "上游有小幅改动但锚点完全兼容，可安全安装", cls: "status-ok" },
    partial: { title: "部分文件已安装，建议重新执行安装以对齐版本", cls: "status-warn" },
    incompatible: { title: "检测到不兼容的上游版本，已拒绝写入", cls: "status-bad" },
    not_found: { title: "未找到 Tonga-Bots 插件目录", cls: "status-bad" },
  };

  const FILE_STATE_TEXT = {
    patched: { text: "已应用补丁", cls: "status-ok" },
    vanilla: { text: "原版基线", cls: "status-warn" },
    upstream_compatible: { text: "锚点兼容", cls: "status-ok" },
    incompatible: { text: "锚点不匹配", cls: "status-bad" },
    missing: { text: "文件缺失", cls: "status-bad" },
  };

  function renderDeploy() {
    const st = state.status;
    els.targetDirInput.value = st.target_dir || "";
    const meta = STATE_LABELS[st.overall] || STATE_LABELS.not_found;
    els.deployHeadline.textContent = meta.title;
    els.deployHeadline.className = meta.cls;
    els.deploySubline.textContent = st.found
      ? `补丁版本 v${st.version}，原版纯净备份：${st.has_backup ? "已建立" : "首次安装时自动创建"}。`
      : "请输入包含 plugin.json 的 Tonga-Bots 文件夹路径，或 Battlefield V 游戏根目录。";

    els.installSummary.textContent = st.found
      ? `${meta.title}，当前目录：${st.target_dir}`
      : "未定位到 Tonga-Bots 插件目录，请先切换到「安装与还原」指定路径。";

    els.installBtn.disabled = !st.found || st.overall === "incompatible";
    els.uninstallBtn.disabled = !st.found || !st.has_backup;

    if (!st.found) {
      els.filesBody.innerHTML = `<tr><td colspan="4" class="empty-row">请先指定有效的 Tonga-Bots 目录。</td></tr>`;
      return;
    }

    const rows = st.files.map((f) => {
      const fm = FILE_STATE_TEXT[f.state] || { text: f.state, cls: "" };
      const countText =
        f.state === "patched"
          ? `${f.hunks_applied} / ${f.hunks_total}`
          : `${f.hunks_matched || 0} / ${f.hunks_total}`;
      const shortHash = f.sha256 ? `${f.sha256.slice(0, 16)}...` : "-";
      return `
        <tr>
          <td>${f.path}</td>
          <td class="${fm.cls}">${fm.text}</td>
          <td class="num">${countText}</td>
          <td class="hash-cell">${shortHash}</td>
        </tr>
      `;
    });

    st.overlays.forEach((o) => {
      rows.push(`
        <tr>
          <td>${o.path}（新增模块）</td>
          <td class="${o.up_to_date ? "status-ok" : "status-warn"}">${o.up_to_date ? "已部署" : o.exists ? "待更新" : "未部署"}</td>
          <td class="num">独立模块</td>
          <td class="hash-cell">-</td>
        </tr>
      `);
    });

    els.filesBody.innerHTML = rows.join("");
  }

  function switchView(name) {
    state.activeView = name;
    els.navTabs.forEach((t) => t.classList.toggle("is-active", t.dataset.view === name));
    els.views.forEach((v) => v.classList.toggle("is-active", v.id === `view-${name}`));
  }

  // Event bindings
  els.navTabs.forEach((tab) => {
    tab.addEventListener("click", () => switchView(tab.dataset.view));
  });

  els.paramSearch.addEventListener("input", () => {
    state.searchQuery = els.paramSearch.value;
    renderParams();
  });

  els.assetSearch.addEventListener("input", () => {
    state.assetQuery = els.assetSearch.value;
    renderAssets();
  });

  els.openSavePresetBtn.addEventListener("click", () => {
    els.savePresetDrawer.hidden = !els.savePresetDrawer.hidden;
    if (!els.savePresetDrawer.hidden) {
      els.customPresetName.focus();
    }
  });

  els.cancelSavePresetBtn.addEventListener("click", () => {
    els.savePresetDrawer.hidden = true;
    els.customPresetName.value = "";
    els.customPresetSub.value = "";
  });

  els.confirmSavePresetBtn.addEventListener("click", async () => {
    const name = els.customPresetName.value.trim();
    const subtitle = els.customPresetSub.value.trim();
    if (!name) {
      showToast("请先输入自定义预设名称");
      els.customPresetName.focus();
      return;
    }
    try {
      const res = await api("/api/presets", {
        method: "POST",
        body: JSON.stringify({ name, subtitle, values: state.values }),
      });
      state.customPresets = res.custom_presets || [];
      if (res.preset && res.preset.id) {
        state.activePreset = res.preset.id;
      }
      els.savePresetDrawer.hidden = true;
      els.customPresetName.value = "";
      els.customPresetSub.value = "";
      renderPresets();
      updateDirtyBar();
      showToast(`已保存自定义预设「${name}」`);
    } catch (err) {
      showToast(`保存预设失败：${err.message}`);
    }
  });

  els.saveBtn.addEventListener("click", async () => {
    els.saveBtn.disabled = true;
    try {
      const res = await api("/api/settings", {
        method: "POST",
        body: JSON.stringify({ values: state.values, preset: state.activePreset }),
      });
      state.values = { ...res.values };
      state.savedSnapshot = { ...res.values };
      updateDirtyBar();
      showToast("配置已写入 data\\settings.txt，重开服务端或切图后生效");
    } catch (err) {
      showToast(`保存失败：${err.message}`);
    } finally {
      updateDirtyBar();
    }
  });

  els.refreshLogsBtn.addEventListener("click", async () => {
    try {
      state.logs = await api("/api/logs");
      renderLogs();
      showToast("已刷新对局统计日志");
    } catch (err) {
      showToast(`刷新失败：${err.message}`);
    }
  });

  els.applyPathBtn.addEventListener("click", async () => {
    try {
      const res = await api("/api/target", {
        method: "POST",
        body: JSON.stringify({ target_dir: els.targetDirInput.value }),
      });
      state.status = res.status;
      state.values = { ...res.settings };
      state.savedSnapshot = { ...res.settings };
      renderDeploy();
      updateDirtyBar();
      renderParams();
      renderRadar();
      renderAssets();
      showToast(res.ok ? "插件目录校验通过" : "该目录下未找到 Tonga-Bots 的 plugin.json");
    } catch (err) {
      showToast(`校验失败：${err.message}`);
    }
  });

  els.installBtn.addEventListener("click", async () => {
    els.installBtn.disabled = true;
    try {
      const res = await api("/api/install", { method: "POST", body: "{}" });
      state.status = res.status;
      if (res.settings) {
        state.values = { ...res.settings };
        state.savedSnapshot = { ...res.settings };
      }
      renderDeploy();
      updateDirtyBar();
      renderParams();
      renderRadar();
      renderAssets();
      showToast(res.message || "补丁安装完成");
    } catch (err) {
      showToast(`安装失败：${err.message}`);
    } finally {
      renderDeploy();
    }
  });

  els.uninstallBtn.addEventListener("click", async () => {
    if (!confirm("确定从纯净备份还原 Tonga-Bots 至原版状态吗？")) return;
    els.uninstallBtn.disabled = true;
    try {
      const res = await api("/api/uninstall", { method: "POST", body: "{}" });
      state.status = res.status;
      if (res.settings) {
        state.values = { ...res.settings };
        state.savedSnapshot = { ...res.settings };
      }
      renderDeploy();
      updateDirtyBar();
      renderParams();
      renderRadar();
      renderAssets();
      showToast(res.message || "已还原至原版");
    } catch (err) {
      showToast(`还原失败：${err.message}`);
    } finally {
      renderDeploy();
    }
  });

  async function init() {
    try {
      const data = await api("/api/bootstrap");
      state.schema = data.schema;
      state.customPresets = data.custom_presets || [];
      state.status = data.status;
      state.values = { ...data.settings };
      state.savedSnapshot = { ...data.settings };
      state.logs = data.logs;
      state.activePreset = detectPreset();

      renderPresets();
      renderCategoryTabs();
      renderAssetGroupTabs();
      updateDirtyBar();
      renderParams();
      renderRadar();
      renderAssets();
      renderLogs();
      renderDeploy();
    } catch (err) {
      els.installSummary.textContent = `初始化失败：${err.message}`;
    }
  }

  init();
})();
