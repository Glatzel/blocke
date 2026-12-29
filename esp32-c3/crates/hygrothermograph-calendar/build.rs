use std::collections::BTreeSet;
use std::env;
use std::fmt::Write as _;
use std::fs;
use std::path::PathBuf;

const BDF_12_REL: &str =
    "../../../hygrothermograph-calendar/ui/fonts/fusion12/fusion-pixel-12px-proportional-zh_hans.bdf";
const BDF_16_REL: &str = "../../../hygrothermograph-calendar/ui/fonts/unifont/unifont-16.bdf";
const REGIONS_REL: &str = "data/cn_regions.txt";

const EXTRA_CHARS: &str = concat!(
    "℃°：，。、~·—…",
    // Dates, weekdays, lunar, Ganzhi, zodiac
    "年月日周时分秒今明后天一二三四五六七八九十初廿卅正冬腊闰农历",
    "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥鼠牛虎兔龙蛇马羊猴鸡狗猪",
    // All 24 Solar Terms
    "立春雨水惊蛰春分清明谷雨立夏小满芒种夏至小暑大暑立秋处暑白露秋分寒露霜降立冬小雪大雪冬至小寒大寒",
    // WMO weather & alert labels
    "晴少云多云阴雾冻雾毛毛雨小雨中雨大雨暴雨阵雨雷阵雨冻雨雨夹雪小雪中雪大雪暴雪正在降近期无水预报高低未来",
    // Wi-Fi provisioning & status labels
    "无线网络配网请家人协助扫码连接热点等待手机成功失败请重试正在同步天气密码打开后自动校时返回主页暖居未连暂无数据",
    // China provinces, municipalities, SARs, and major/prefecture-level city Hanzi
    "北京天津上海重庆河北山西辽宁吉林黑龙江江苏浙江安徽福建江西山东河南湖北湖南广东海南四川贵州云南陕西甘肃青海台湾内蒙古广西西藏宁夏新疆香港澳门",
    "市省区县自治州盟旗石家庄唐山秦皇岛邯郸邢台保定张家口承德沧州廊坊衡水太原大同阳泉长治晋城朔州晋中运城忻州临汾吕梁",
    "呼和浩特包头乌海赤峰通辽鄂尔多斯呼伦贝尔巴彦淖尔乌兰察布沈阳大连鞍山抚顺本溪丹东锦州营口阜新辽阳盘锦铁岭朝阳葫芦岛",
    "长春吉林四平辽源通化白山松原白城延边哈尔滨齐齐哈尔鸡西鹤岗双鸭山大庆伊春佳木斯七台河牡丹江黑河绥化大兴安岭",
    "南京无锡徐州常州苏州南通连云港淮安盐城扬州镇江泰州宿迁杭州宁波温州嘉兴湖州绍兴金华衢州舟山台州丽水",
    "合肥芜湖蚌埠淮南马鞍山淮北铜陵安庆黄山滁州阜阳宿州六安亳州池州宣城福州厦门莆田三明泉州漳州南平龙岩宁德",
    "南昌景德镇萍乡九江新余鹰潭赣州吉安宜春抚州上饶济南青岛淄博枣庄东营烟台潍坊济宁泰安威海日照临沂德州聊城滨州菏泽",
    "郑州开封洛阳平顶山安阳鹤壁新乡焦作濮阳许昌漯河三门峡南阳商丘信阳周口驻马店武汉黄石十堰宜昌襄阳鄂州荆门孝感荆州黄冈咸宁随州恩施",
    "长沙株洲湘潭衡阳邵阳岳阳常德张家界益阳郴州永州怀化娄底湘西广州韶关深圳珠海汕头佛山江门湛江茂名肇庆惠州梅州汕尾河源阳江清远东莞中山潮州揭阳云浮",
    "南宁柳州桂林梧州北海防城港钦州贵港玉林百色贺州河池来宾崇左海口三亚三沙儋州成都自贡攀枝花泸州德阳绵阳广元遂宁内江乐山南充眉山宜宾广安达州雅安巴中资阳阿坝甘孜凉山",
    "贵阳六盘水遵义安顺毕节铜仁黔西南黔东南黔南昆明曲靖玉溪保山昭通丽江普洱临沧楚雄红河文山西双版纳大理德宏怒江迪庆拉萨日喀则昌都林芝山南那曲阿里",
    "西安铜川宝鸡咸阳渭南延安汉中榆林安康商洛兰州嘉峪关金昌白银天水武威张掖平凉酒泉庆阳定西陇南临夏甘南西宁海东海北黄南海南果洛玉树海西",
    "银川石嘴山吴忠固原中卫乌鲁木齐克拉玛依吐鲁番哈密昌吉博尔塔拉巴音郭楞阿克苏克孜勒苏喀什和田伊犁塔城阿勒泰高雄台中台南新北桃园"
);

#[derive(Clone)]
struct Glyph {
    code: u32,
    dwx: i8,
    bbw: u8,
    bbh: u8,
    bbx: i8,
    bby: i8,
    rows: Vec<Vec<u8>>,
}

fn target_codepoints() -> BTreeSet<u32> {
    let mut set = BTreeSet::new();
    for b in 0x20u32..=0x7Eu32 {
        set.insert(b);
    }
    for ch in EXTRA_CHARS.chars() {
        set.insert(ch as u32);
    }
    set
}

fn parse_hex_row(hex: &str, bbw: usize) -> Vec<u8> {
    let byte_len = bbw.div_ceil(8);
    let mut out = vec![0u8; byte_len];
    let bytes = hex.as_bytes();
    for (i, slot) in out.iter_mut().enumerate() {
        let hi = bytes.get(i * 2).copied().unwrap_or(b'0');
        let lo = bytes.get(i * 2 + 1).copied().unwrap_or(b'0');
        let h = char::from(hi).to_digit(16).unwrap_or(0) as u8;
        let l = char::from(lo).to_digit(16).unwrap_or(0) as u8;
        *slot = (h << 4) | l;
    }
    out
}

fn load_subset(path: &PathBuf, wanted: &BTreeSet<u32>) -> Vec<Glyph> {
    if !path.exists() {
        return Vec::new();
    }
    let text = fs::read_to_string(path).expect("read BDF font file");
    let mut glyphs = Vec::new();
    let mut enc: Option<u32> = None;
    let mut dwx: i8 = 0;
    let mut bbw: u8 = 0;
    let mut bbh: u8 = 0;
    let mut bbx: i8 = 0;
    let mut bby: i8 = 0;
    let mut in_bitmap = false;
    let mut rows: Vec<Vec<u8>> = Vec::new();

    for raw in text.lines() {
        let line = raw.trim();
        if let Some(rest) = line.strip_prefix("ENCODING ") {
            let v: i64 = rest.trim().parse().unwrap_or(-1);
            if v >= 0 && wanted.contains(&(v as u32)) {
                enc = Some(v as u32);
            } else {
                enc = None;
            }
        } else if let Some(rest) = line.strip_prefix("DWIDTH ") {
            if enc.is_some() {
                dwx = rest
                    .split_whitespace()
                    .next()
                    .and_then(|s| s.parse::<i8>().ok())
                    .unwrap_or(8);
            }
        } else if let Some(rest) = line.strip_prefix("BBX ") {
            if enc.is_some() {
                let mut it = rest.split_whitespace();
                bbw = it.next().and_then(|s| s.parse().ok()).unwrap_or(0);
                bbh = it.next().and_then(|s| s.parse().ok()).unwrap_or(0);
                bbx = it.next().and_then(|s| s.parse().ok()).unwrap_or(0);
                bby = it.next().and_then(|s| s.parse().ok()).unwrap_or(0);
            }
        } else if line == "BITMAP" {
            if enc.is_some() {
                in_bitmap = true;
                rows.clear();
            }
        } else if line == "ENDCHAR" {
            if let Some(code) = enc.take() {
                glyphs.push(Glyph {
                    code,
                    dwx,
                    bbw,
                    bbh,
                    bbx,
                    bby,
                    rows: std::mem::take(&mut rows),
                });
            }
            in_bitmap = false;
        } else if in_bitmap && !line.is_empty() {
            rows.push(parse_hex_row(line, bbw as usize));
        }
    }

    glyphs.sort_by_key(|g| g.code);
    glyphs
}

fn emit_font(out: &mut String, prefix: &str, glyphs: &[Glyph]) {
    let mut bitmap = Vec::<u8>::new();
    let _ = writeln!(out, "pub const {prefix}_GLYPHS: &[GlyphEntry] = &[");
    for g in glyphs {
        let off = bitmap.len() as u32;
        for row in &g.rows {
            bitmap.extend_from_slice(row);
        }
        let _ = writeln!(
            out,
            "    GlyphEntry {{ code: {}, dwx: {}, bbw: {}, bbh: {}, bbx: {}, bby: {}, bitmap_off: {} }},",
            g.code, g.dwx, g.bbw, g.bbh, g.bbx, g.bby, off
        );
    }
    let _ = writeln!(out, "];");
    let _ = write!(out, "pub const {prefix}_BITMAP: &[u8] = &[");
    for (i, b) in bitmap.iter().enumerate() {
        if i % 24 == 0 {
            out.push_str("\n    ");
        }
        let _ = write!(out, "{b:#04x},");
    }
    let _ = writeln!(out, "\n];");
}

fn main() {
    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").expect("CARGO_MANIFEST_DIR"));
    let out_dir = PathBuf::from(env::var("OUT_DIR").expect("OUT_DIR"));
    let p12 = manifest_dir.join(BDF_12_REL);
    let p16 = manifest_dir.join(BDF_16_REL);
    let regions_path = manifest_dir.join(REGIONS_REL);

    println!("cargo::rerun-if-changed=build.rs");
    println!("cargo::rerun-if-changed=src/calendar.rs");
    println!("cargo::rerun-if-changed=src/config.rs");
    println!("cargo::rerun-if-changed=src/main.rs");
    println!("cargo::rerun-if-changed=src/net.rs");
    println!("cargo::rerun-if-changed=src/qr.rs");
    println!("cargo::rerun-if-changed=src/storage.rs");
    println!("cargo::rerun-if-changed=src/ui.rs");
    println!("cargo::rerun-if-changed={}", regions_path.display());
    println!("cargo::rerun-if-changed={}", p12.display());
    println!("cargo::rerun-if-changed={}", p16.display());

    let build_id = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs() as u32)
        .unwrap_or(1);

    let mut wanted = target_codepoints();
    let regions_raw = fs::read_to_string(&regions_path).expect("read data/cn_regions.txt");
    let mut regions_compact = String::with_capacity(regions_raw.len() + 2048);
    for raw_line in regions_raw.lines() {
        let line = raw_line.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        assert!(
            !line.contains('"') && !line.contains('\\'),
            "forbidden quote/backslash in cn_regions.txt: {line}"
        );
        let name = if let Some(rest) = line.strip_prefix('>') {
            rest
        } else if let Some(rest) = line.strip_prefix(':') {
            rest
        } else {
            line.split(',').next().unwrap_or("")
        };
        for ch in name.chars() {
            wanted.insert(ch as u32);
        }
        regions_compact.push_str(line);
        regions_compact.push_str("\\n");
    }
    assert!(
        !regions_compact.contains("\"#"),
        "forbidden raw-string terminator in REGIONS_JS"
    );
    let regions_js_rs = format!(
        "pub const REGIONS_JS: &[u8] = r#\"window.CN_RAW=\"{regions_compact}\";\"#.as_bytes();\n"
    );
    fs::write(out_dir.join("regions_gen.rs"), regions_js_rs).expect("write regions_gen.rs");

    let g12 = load_subset(&p12, &wanted);
    let g16 = load_subset(&p16, &wanted);

    let mut out = String::new();
    let _ = writeln!(out, "pub const BUILD_ID: u32 = {build_id};\n");
    let _ = writeln!(
        out,
        "#[derive(Clone, Copy)]\n\
         pub struct GlyphEntry {{\n\
             pub code: u32,\n\
             pub dwx: i8,\n\
             pub bbw: u8,\n\
             pub bbh: u8,\n\
             pub bbx: i8,\n\
             pub bby: i8,\n\
             pub bitmap_off: u32,\n\
         }}\n"
    );
    emit_font(&mut out, "FONT12", &g12);
    emit_font(&mut out, "FONT16", &g16);

    fs::write(out_dir.join("fonts_gen.rs"), out).expect("write fonts_gen.rs");
}
