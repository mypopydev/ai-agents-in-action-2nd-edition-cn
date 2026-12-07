-- 构建期把「独立图片段落 + 紧随的 blockquote 图注」合成一个可浮动 figure。
--
-- 为什么要浮动：不缩图片时，纵向长图经 \pandocbounded 按 \linewidth 缩放后
-- 仍有 0.8\textheight 左右，是一个不可分割的大盒子。若它只是正文段落里的
-- \includegraphics，LaTeX 只能在它前面断页，上一页底部留下一大块空白；
-- 变成 figure[htbp] 后，图被推迟到放得下的页，后续文字继续回填当前页。
-- 图注（blockquote）一并放进 \caption*{}，避免图漂走后图注留在正文流里。
--
-- 用法：pandoc --lua-filter=tools/image_float.lua

local function escape(s)
  s = s:gsub('\\', '\001')
  s = s:gsub('([{}%%#$&_])', '\\%1')
  s = s:gsub('\001', '\\textbackslash{}')
  return s
end

local function inlines_to_latex(inlines)
  local out = {}
  for _, el in ipairs(inlines) do
    local t = el.t
    if t == 'Str' then
      out[#out + 1] = escape(el.text)
    elseif t == 'Space' then
      out[#out + 1] = ' '
    elseif t == 'SoftBreak' or t == 'LineBreak' then
      out[#out + 1] = ' '
    elseif t == 'Strong' then
      out[#out + 1] = '\\textbf{' .. inlines_to_latex(el.content) .. '}'
    elseif t == 'Emph' then
      out[#out + 1] = '\\emph{' .. inlines_to_latex(el.content) .. '}'
    elseif t == 'Code' then
      out[#out + 1] = '\\texttt{' .. escape(el.text) .. '}'
    elseif el.content then
      -- Link / Quoted / Span / 各类行内装饰：保留内层文本
      out[#out + 1] = inlines_to_latex(el.content)
    else
      out[#out + 1] = escape(pandoc.utils.stringify(el))
    end
  end
  return table.concat(out)
end

local function quote_text(bq)
  local parts = {}
  for _, blk in ipairs(bq.content) do
    if blk.t == 'Para' or blk.t == 'Plain' then
      parts[#parts + 1] = inlines_to_latex(blk.content)
    elseif blk.content then
      for _, sub in ipairs(blk.content) do
        if sub.t == 'Para' or sub.t == 'Plain' then
          parts[#parts + 1] = inlines_to_latex(sub.content)
        end
      end
    end
  end
  return table.concat(parts, '\\par ')
end

function Blocks(blocks)
  local out = pandoc.List()
  local i = 1
  while i <= #blocks do
    local b = blocks[i]
    local img = nil
    if b.t == 'Para' and #b.content == 1 and b.content[1].t == 'Image' then
      img = b.content[1]
    end
    if img then
      local cap, j = '', i + 1
      local nxt = blocks[j]
      if nxt and nxt.t == 'BlockQuote' then
        cap = quote_text(nxt)
        j = j + 1
      end
      local tex = '\\begin{figure}[htbp]\n\\centering\n'
        .. '\\pandocbounded{\\includegraphics[keepaspectratio]{' .. img.src .. '}}\n'
      if cap ~= '' then
        tex = tex .. '\\caption*{' .. cap .. '}\n'
      end
      tex = tex .. '\\end{figure}'
      out:insert(pandoc.RawBlock('latex', tex))
      i = j
    else
      out:insert(b)
      i = i + 1
    end
  end
  return out
end
