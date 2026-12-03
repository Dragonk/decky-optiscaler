import { afterEach, describe, expect, it } from "vitest";
import { lang, pickLang, setLang, t } from "./i18n";
import { ZH } from "./i18n/zh";

afterEach(() => setLang("en"));

describe("pickLang", () => {
  it("follows the webview locale", () => {
    expect(pickLang("pl-PL", undefined)).toBe("pl");
    expect(pickLang("pl", "english")).toBe("pl");
  });

  it("trusts the Steam language when the webview stays English", () => {
    expect(pickLang("en-US", "polish")).toBe("pl");
    expect(pickLang("", "polish")).toBe("pl");
  });

  it("falls back to English", () => {
    expect(pickLang("en-US", "english")).toBe("en");
    expect(pickLang("de-DE", "german")).toBe("en");
    expect(pickLang(undefined, undefined)).toBe("en");
  });

  it.each(["zh", "zh-CN", "zh-SG", "zh-Hans", "zh-Hans-CN", "ZH-cn"])(
    "recognizes the Simplified Chinese locale %s",
    (locale) => expect(pickLang(locale, "english")).toBe("zh"),
  );

  it("uses Steam's Simplified Chinese language when the webview stays English", () => {
    expect(pickLang("en-US", "schinese")).toBe("zh");
    expect(pickLang(undefined, "SChinese")).toBe("zh");
  });

  it("preserves the existing Polish priority when language signals disagree", () => {
    expect(pickLang("pl-PL", "schinese")).toBe("pl");
    expect(pickLang("zh-CN", "polish")).toBe("pl");
  });

  it.each(["zh-TW", "zh-HK", "zh-Hant", "zh-Hant-TW"])(
    "does not treat the Traditional Chinese locale %s as Simplified Chinese",
    (locale) => expect(pickLang(locale, "tchinese")).toBe("en"),
  );
});

describe("Simplified Chinese translations", () => {
  it("keeps English as the initial language", () => {
    expect(lang()).toBe("en");
    expect(t("Launch options not set")).toBe("Launch options not set");
  });

  it("uses the existing positional arguments for translated messages", () => {
    setLang("zh");
    expect(t("Launch options not set")).toBe("启动选项未设置");
    expect(t("Installed as {0}.", ["dxgi.dll"])).toBe("已安装为 dxgi.dll。");
    expect(t("{0} games on the list", [0])).toBe("列表中共有 0 款游戏");
    expect(t("Into {0}, next to the executable that renders the game.", ["/games/Example"]))
      .toBe("安装到 /games/Example，与渲染游戏的可执行文件放在一起。");
  });

  it.each(["en", "pl", "zh"] as const)("falls back to source text safely in %s", (language) => {
    setLang(language);
    expect(t("New upstream message {0}", ["dxgi.dll"])).toBe("New upstream message dxgi.dll");
    for (const key of ["constructor", "toString", "__proto__", "hasOwnProperty"]) {
      expect(t(key)).toBe(key);
    }
  });

  it("keeps Polish translations available after switching from Chinese", () => {
    setLang("zh");
    setLang("pl");
    expect(t("Installed as {0}.", ["dxgi.dll"])).toBe("Zainstalowano jako dxgi.dll.");
  });

  it("preserves every positional placeholder in the dictionary", () => {
    const placeholders = (text: string) => [...new Set(text.match(/\{\d+\}/g) ?? [])].sort();
    for (const [source, translation] of Object.entries(ZH)) {
      expect(translation.length, source).toBeGreaterThan(0);
      expect(placeholders(translation), source).toEqual(placeholders(source));
    }
  });
});
