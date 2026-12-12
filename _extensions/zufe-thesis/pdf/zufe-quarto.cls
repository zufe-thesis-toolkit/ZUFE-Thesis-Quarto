% Zhejiang University of Finance & Economics
% This is file "zufe.cls".
% 
\NeedsTeXFormat{LaTeX2e}[1995/12/01]
% Layout source: sqsssq/ZUFE-Thesis v2.0.2 (02095c182d).
\newcommand{\zufeTemplateVersion}{2.1.4}
\newcommand{\zufeTemplateName}{ZUFE-Thesis}
\ProvidesClass{zufe-quarto}
    [2026/11/29 v\zufeTemplateVersion\space ZUFE-Thesis Quarto class]

% 学位类型（本科 / 硕士 / 博士），三者互斥，默认为本科
\newif\ifzufeBachelor
\newif\ifzufeMaster
\newif\ifzufeDoctor
\newif\ifzufe@degreeselected
\newif\ifanony
\newif\ifzufe@provenance
\zufe@provenancetrue

% 判断是否有副标题，默认没有
\newif\ifhaveSubTitle\haveSubTitlefalse
% 有副标题则将值设为true，显示副标题
\newcommand{\have@SubTitle}{}
\newcommand{\haveSub}[1]{\haveSubTitletrue\renewcommand{\have@SubTitle}{#1}}

% 字号----------------------------------------------------------------
\DeclareRobustCommand{\chuhao}{\fontsize{42pt}{50.4pt}\selectfont}
\DeclareRobustCommand{\xiaochu}{\fontsize{36pt}{43.2pt}\selectfont}
\DeclareRobustCommand{\yihao}{\fontsize{26pt}{31.2pt}\selectfont}
\DeclareRobustCommand{\xiaoyi}{\fontsize{24pt}{28.8pt}\selectfont}
\DeclareRobustCommand{\erhao}{\fontsize{22pt}{26.4pt}\selectfont}
\DeclareRobustCommand{\xiaoer}{\fontsize{18pt}{21.6pt}\selectfont}
\DeclareRobustCommand{\sanhao}{\fontsize{16pt}{19.2pt}\selectfont}
\DeclareRobustCommand{\xiaosan}{\fontsize{15pt}{18pt}\selectfont}
\DeclareRobustCommand{\sihao}{\fontsize{14pt}{16.8pt}\selectfont}
\DeclareRobustCommand{\shisanbang}{\fontsize{13pt}{15.pt}\selectfont}
\DeclareRobustCommand{\xiaosi}{\fontsize{12pt}{14.4pt}\selectfont}
\DeclareRobustCommand{\wuhao}{\fontsize{10.5pt}{12.6pt}\selectfont}
\DeclareRobustCommand{\xiaowu}{\fontsize{9pt}{10.8pt}\selectfont}
\DeclareRobustCommand{\liuhao}{\fontsize{7.5pt}{9pt}\selectfont}
\DeclareRobustCommand{\xiaoliu}{\fontsize{6.5pt}{7.8pt}\selectfont}
\DeclareRobustCommand{\qihao}{\fontsize{5.5pt}{6.6pt}\selectfont}
\DeclareRobustCommand{\bahao}{\fontsize{5pt}{6pt}\selectfont}
% 字号----------------------------------------------------------------


\DeclareOption{bachelor}{\zufe@degreeselectedtrue\zufeBachelortrue\zufeMasterfalse\zufeDoctorfalse}
\DeclareOption{master}{\zufe@degreeselectedtrue\zufeMastertrue\zufeBachelorfalse\zufeDoctorfalse}
\DeclareOption{doctor}{\zufe@degreeselectedtrue\zufeDoctortrue\zufeBachelorfalse\zufeMasterfalse}
% 匿名版本同时关闭模板 provenance：默认元数据含 “ZUFE” 与
% “Zhejiang University of Finance and Economics”，会暴露学校信息
\DeclareOption{anony}{\anonytrue\zufe@provenancefalse}
\DeclareOption{noprovenance}{\zufe@provenancefalse}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{ctexbook}}

\ProcessOptions\relax

% 未显式指定学位类型时默认为本科
\ifzufe@degreeselected\else\zufeBachelortrue\fi


\LoadClass[UTF8,zihao=-4,oneside,openany,fontset=none]{ctexbook}

\RequirePackage[a4paper,left=2.5cm,right=2.5cm,top=3.5cm,bottom=2.5cm]{geometry}
\RequirePackage{xeCJK}
\RequirePackage{titletoc}
  % \RequirePackage{fontspec}
\RequirePackage{setspace}
\RequirePackage{graphicx}
\RequirePackage{fancyhdr}
\RequirePackage{booktabs}
\RequirePackage{multirow}
\RequirePackage{caption}
\RequirePackage{tikz}
\RequirePackage{etoolbox}
\RequirePackage{hyperref}
\RequirePackage{xcolor}
\RequirePackage{array}
\RequirePackage{amsmath}
\RequirePackage{amssymb}

% Preserve the engine's nesting limit and report the offending source line.
\renewcommand{\@toodeep}{%
  \ClassError{zufe-quarto}{[ZUFE-LIST] Too deeply nested.\MessageBreak
    列表嵌套过深，请减少缩进或将外层改成小节}{Check the list or quote at the line reported below.}}

% Only used locally for a Quarto display between two text paragraphs.
% Keep the same skips even if the preceding line is short.
\newcommand{\zufeDisplaySpacing}{%
  \abovedisplayskip=10pt
  \belowdisplayskip=\abovedisplayskip
  \abovedisplayshortskip=\abovedisplayskip
  \belowdisplayshortskip=\belowdisplayskip
}

% Inspect the actual display after TeX has shrunk any available glue.
% Measuring the natural width in a second box would reject equations that fit.
\newcommand{\zufeCheckDisplay}[1]{%
  \ifnum\badness>10000\relax
    \ClassError{zufe-quarto}{[ZUFE-MATH-WIDTH] #1 is too wide.\MessageBreak
      公式超出版心，请用 aligned 将长公式拆成多行}{Check the equation immediately above this line.}%
  \fi}


\hypersetup{
  hypertexnames=false,
}

% \zufeTemplateVersion 与 \zufeTemplateName 已在文件开头定义（\ProvidesClass 要用）
\newcommand{\zufeTemplateSignature}{ZUFE-Thesis LaTeX Template v\zufeTemplateVersion}

\AtBeginDocument{%
  \ifzufe@provenance
    \special{pdf:docinfo <<
      /Creator (\zufeTemplateSignature)
      /Producer (\zufeTemplateName)
      /Subject (Generated with the ZUFE-Thesis LaTeX template)
      /Keywords (ZUFE-Thesis, ZUFE, LaTeX thesis template, Zhejiang University of Finance and Economics)
    >>}%
    \hypersetup{
      pdfcreator={\zufeTemplateSignature},
      pdfproducer={\zufeTemplateName},
      pdfsubject={Generated with the ZUFE-Thesis LaTeX template},
      pdfkeywords={ZUFE-Thesis, ZUFE, LaTeX thesis template, Zhejiang University of Finance and Economics}
    }%
  \fi
}

\RequirePackage[
  backend=biber,
  style=gb7714-2015,
  gbalign=gb7714-2015,
  gbnamefmt=lowercase,
  gbpub=false,
  doi=false,
  url=false,
  eprint=false,
  isbn=false,
]{biblatex}

% 参考文献
% \addbibresource{./Reference.bib}


% 扩展资源中的原版文件优先；没有文件时仅查找同名系统字形。
\newcommand{\zufe@font}[3]{%
  \IfFileExists{zufe-quarto-assets/fonts/#2}
    {\def#1{zufe-quarto-assets/fonts/#2}}
    {\def#1{#3}}%
}
\IfFileExists{zufe-quarto-assets/fonts/simsun.ttf}
  {\zufe@font\zufe@song{simsun.ttf}{SimSun}}
  {\zufe@font\zufe@song{simsun.ttc}{SimSun}}
\zufe@font\zufe@hei{simhei.ttf}{SimHei}
\zufe@font\zufe@kai{simkai.ttf}{KaiTi}
\zufe@font\zufe@fang{simfang.ttf}{FangSong}
\zufe@font\zufe@li{simli.ttf}{LiSu}
\zufe@font\zufe@times{times.ttf}{TimesNewRomanPSMT}
\zufe@font\zufe@timesbold{timesbd.ttf}{TimesNewRomanPS-BoldMT}
\zufe@font\zufe@timesitalic{timesi.ttf}{TimesNewRomanPS-ItalicMT}
\zufe@font\zufe@timesbolditalic{timesbi.ttf}{TimesNewRomanPS-BoldItalicMT}

\newcommand{\zufe@CJKfamily}[2]{%
  \setCJKfamilyfont{#1}[IgnoreFontspecFile,NFSSFamily=zufe#1,AutoFakeBold,AutoFakeSlant]{#2}%
  \expandafter\providecommand\csname#1\endcsname{}%
  \expandafter\renewcommand\csname#1\endcsname{\CJKfamily{#1}}%
}
\zufe@CJKfamily{songti}{\zufe@song}
\zufe@CJKfamily{heiti}{\zufe@hei}
\zufe@CJKfamily{kaishu}{\zufe@kai}
\zufe@CJKfamily{fangsong}{\zufe@fang}
\zufe@CJKfamily{lishu}{\zufe@li}
\setCJKmainfont[IgnoreFontspecFile,NFSSFamily=zufecjkmain,AutoFakeBold,AutoFakeSlant]{\zufe@song}
\setCJKsansfont[IgnoreFontspecFile,NFSSFamily=zufecjksans,AutoFakeBold,AutoFakeSlant]{\zufe@hei}
\setCJKmonofont[IgnoreFontspecFile,NFSSFamily=zufecjkmono,AutoFakeBold,AutoFakeSlant]{\zufe@fang}
\providecommand{\mystsong}{}\renewcommand{\mystsong}{\songti}
\providecommand{\mystkaiti}{}\renewcommand{\mystkaiti}{\kaishu}
\providecommand{\xihei}{}\renewcommand{\xihei}{\heiti}
\setmainfont[IgnoreFontspecFile,NFSSFamily=zufemain,
  BoldFont={\zufe@timesbold}, ItalicFont={\zufe@timesitalic},
  BoldItalicFont={\zufe@timesbolditalic}]{\zufe@times}
% TeX 原生 LM 定义保留光学字号、斜体、倾斜与小型大写字形。
\renewcommand{\sfdefault}{lmss}
\renewcommand{\ttdefault}{lmtt}
\tracinglostchars=3

\pdfstringdefDisableCommands{%
  \def\textcolor#1#2{#2}%
  \def\underline#1{#1}%
  \def\ziju#1{}%
  \def\heiti{}%
  \def\mystsong{}%
  \def\mystkaiti{}%
  \def\xihei{}%
  \def\lishu{}%
}

\newcommand{\schoolName}{浙江财经大学}
\newcommand{\schoolNameEN}{ZHEJIANG UNIVERSITY OF FINANCE AND ECONOMICS}
\newcommand{\schoolCode}{11482}
% 匿名（盲审）版本：凡是能识别出学校的信息都替换为占位符。
% 个人信息的隐藏由各封面自行处理（姓名、学号、导师、学院、专业、班级）。
\ifanony
  \renewcommand{\schoolName}{XX大学}
  \renewcommand{\schoolNameEN}{XX UNIVERSITY}
  \renewcommand{\schoolCode}{XXXXX}
\fi

% 学位类型对应的资源目录与称谓
\newcommand{\zufeDegreeDir}{\ifzufeBachelor bachelor\else graduate\fi}
\newcommand{\zufeDegreeName}{本科}
\newcommand{\zufeThesisLabelEN}{}
\ifzufeMaster
  \renewcommand{\zufeDegreeName}{硕士}
  \renewcommand{\zufeThesisLabelEN}{MASTER\ \ THESIS}
\fi
\ifzufeDoctor
  \renewcommand{\zufeDegreeName}{博士}
  \renewcommand{\zufeThesisLabelEN}{DOCTORAL\ THESIS}
\fi

% 三类学位共用匿名图，具名硕博共用拆分的校徽和校名。
\newcommand{\zufeLogoDir}{zufe-quarto-assets/InitFile}
\newcommand{\schoolLogoPath}{\zufeLogoDir/schoolLogo.png}
\newcommand{\schoolEmblemPath}{\zufeLogoDir/emblem.png}
\newcommand{\schoolNameImagePath}{\zufeLogoDir/schoolName.png}
\newif\ifzufeShowNameImage
\zufeShowNameImagetrue
\ifanony
  \renewcommand{\schoolLogoPath}{\zufeLogoDir/anonyLogo.png}
  \renewcommand{\schoolEmblemPath}{\schoolLogoPath}
  \zufeShowNameImagefalse
\fi

% 封面字段下划线（本科、硕士、博士封面共用）
\newcommand\dunderline[3][-1pt]{{%
  \setbox0=\hbox{#3}
  \ooalign{\copy0\cr\rule[\dimexpr#1-#2\relax]{\wd0}{#2}}}}

% 学位论文封面字段：黑体标签 + 楷体下划线取值（硕士/博士封面共用）
\newlength{\zufe@coverlabelwidth}
\setlength{\zufe@coverlabelwidth}{26mm}
\newlength{\zufe@covervaluewidth}
\setlength{\zufe@covervaluewidth}{84mm}
\newcommand{\zufeCoverField}[2]{%
  \makebox[\zufe@coverlabelwidth][l]{\heiti\bfseries\zihao{3}#1}%
  \underline{\parbox[b]{\zufe@covervaluewidth}{\centering\kaishu\zihao{3}#2}}%
}

% 封面题目的行距：原为 3 号字行距 25.05pt，这里压到近一半的 14pt。
% 主标题无论自动换行还是用 \\ 手动断行，走的都是这个行距，二者一致，
% 便于按版面手动选断点；再小（如 12.5pt）则末行深度不足，下划线会切到字脚。
\newlength{\zufe@titlebaseline}
\setlength{\zufe@titlebaseline}{14pt}

% 多行封面字段：取值可换行，标签相对整个取值块垂直居中，下划线贴末行文字。
% 下划线交给 \underline 处理——它与 \zufeCoverField 用的是同一条规则，
% 于是两类字段的下划线到文字距离一致（实测单行 0.63mm、多行 0.76mm）。
% 早期版本自己用 \rule 画线，并为多行补了 2pt 余量，结果题目栏的下划线比其它字段
% 低 2.29mm，单行题目时尤其明显；改用 \underline 后该差异消失。
\newbox\zufe@coverfieldbox
\newbox\zufe@coverlabelbox

% 标签基线的附加偏移。\underline 会在取值块下方额外占一条线的高度，
% 使取值块整体视觉重心偏下；若只按两盒子中心差抬高标签，题目栏的
% 「标签相对取值」会比普通字段低约 1.7mm（普通字段实测 -0.30mm，题目栏 -1.99mm）。
% 这里再从抬高量中减去 4.5pt，把两者的相对位置拉平（实测 -0.25mm）。
\newlength{\zufe@coverlabelshift}
\setlength{\zufe@coverlabelshift}{4.5pt}

\newcommand{\zufeCoverTitleField}[2]{%
  % 题目、副题与作者等字段共用取值栏，各行都在完整横线上居中。
  \setbox\zufe@coverfieldbox=\hbox{\parbox[b]{\zufe@covervaluewidth}{\centering
    \kaishu\fontsize{16.06pt}{\zufe@titlebaseline}\selectfont#2}}%
  % 以整块文字底部为字段基线，避免副题的续行挤占题目横线与作者行之间的留白。
  \setbox\zufe@coverfieldbox=\hbox{\raise\dp\zufe@coverfieldbox\box\zufe@coverfieldbox}%
  \setbox\zufe@coverlabelbox=\hbox{\heiti\bfseries\zihao{3}#1}%
  % 抬高量按两盒子的垂直中心差计算，再减去 \zufe@coverlabelshift；
  % [0pt][0pt] 让标签不参与行高，字段行高始终由取值块决定
  \makebox[\zufe@coverlabelwidth][l]{\raisebox{\dimexpr 0.5\dimexpr\ht\zufe@coverfieldbox
    -\dp\zufe@coverfieldbox-\ht\zufe@coverlabelbox+\dp\zufe@coverlabelbox\relax
    -\zufe@coverlabelshift\relax}[0pt][0pt]%
    {\box\zufe@coverlabelbox}}%
  \underline{\box\zufe@coverfieldbox}%
}
\let\zufeCoverMultiField\zufeCoverTitleField

% 封面字段内的副标题行：楷体小四，破折号前缀。
% 五个连字符经 TeX 连字展开为「——」，与本科封面、摘要页的副标题前缀一致。
% 副标题与末行主标题的基线距离取 \zufe@titlebaseline，与主标题自身换行的行距一致：
% 先排副标题，再按「目标基线距 - 末行主标题深度 - 副标题行高」补足竖向间距。
\newbox\zufe@subtitlebox
\newcommand{\zufeCoverSubField}[1]{%
  \par
  \setbox\zufe@subtitlebox\hbox{\parbox[t]{\linewidth}{\centering
    % 有限、相等的左右伸缩使 TeX 能在换行时平衡长短，避免英文尾词单占一行。
    \kaishu\zihao{-4}\baselineskip=\zufe@titlebaseline
    \leftskip=0pt plus \linewidth\rightskip=\leftskip\relax-----#1\par}}%
  \vspace{\dimexpr\zufe@titlebaseline-\prevdepth-\ht\zufe@subtitlebox\relax}%
  \noindent\box\zufe@subtitlebox%
}

\fancypagestyle{ZUFEThesis}{
  % 页眉高度
  \setlength{\headheight}{20pt}
  % 页码高度（不完美，比规定稍微靠下 2mm）
  \setlength{\footskip}{14pt}

  \fancyhf{}
  % 定义页眉、页码
  \ifzufeBachelor
    \ifnum\reportStyle=0
      \fancyhead[C]{\xiaowu\ziju{0.08}\songti{\schoolName 本科生毕业论文（设计）}}
    \else
      \fancyhead[C]{\xiaowu\ziju{0.08}\songti{\schoolName 本科生专业实践报告（专业实践{\reportStyle}）}}
    \fi
  \else
    \fancyhead[C]{\xiaowu\ziju{0.08}\songti{\schoolName\zufeDegreeName 学位论文}}
  \fi
  \fancyfoot[C]{\songti\zihao{5} \thepage}
  % 页眉分割线稍微粗一些
  \renewcommand{\headrulewidth}{0.4pt}
}


\ctexset{chapter={
    name = {},
    number = {\arabic{chapter}},
    format = {\heiti \bfseries \centering \zihao{3}},
    aftername = \hspace{9bp},
    pagestyle = ZUFEThesis,
    beforeskip = 32bp,
    afterskip = 32bp,
    fixskip = true,
    % 防止 chapter 换页
    % break = {}
  }
}

\ctexset{section={
    number = {\thechapter.\hspace{4bp}\arabic{section}},
    format = {\heiti \raggedright \bfseries \zihao{4}},
    aftername = \hspace{8bp},
    beforeskip = 20bp plus 1ex minus .2ex,
    afterskip = 18bp plus .2ex,
    fixskip = true,
  }
}

\ctexset{subsection={
    number = {\thechapter.\hspace{3bp}\arabic{section}.\hspace{3bp}\arabic{subsection}},
    format = {\heiti \bfseries \raggedright \zihao{-4}},
    aftername = \hspace{7bp},
    beforeskip = 17bp plus 1ex minus .2ex,
    afterskip = 14bp plus .2ex,
    fixskip = true,
  }
}

\addtocontents{toc}{\protect\hypersetup{hidelinks}}

\renewcommand{\contentsname}{
  \fontsize{16pt}{\baselineskip}
  \normalfont\heiti{目~~~~录}
  \vspace{-8pt}
}
\titlecontents{chapter}[0pt]{\songti \zihao{-4}}
{\thecontentslabel\hspace{\ccwd}}{}
{\hspace{.5em}\titlerule*{.}\contentspage}
\titlecontents{section}[1\ccwd]{\songti \zihao{-4}}
{\thecontentslabel\hspace{\ccwd}}{}
{\hspace{.5em}\titlerule*{.}\contentspage}
\titlecontents{subsection}[2\ccwd]{\songti \zihao{-4}}
{\thecontentslabel\hspace{\ccwd}}{}
{\hspace{.5em}\titlerule*{.}\contentspage}

\renewcommand{\frontmatter}{
  \pagenumbering{Roman}
  \pagestyle{ZUFEThesis}
}

\renewcommand{\mainmatter}{
  \pagenumbering{arabic}
  \pagestyle{ZUFEThesis}
}

\setlength{\abovecaptionskip}{11pt}
\setlength{\belowcaptionskip}{9pt}

\renewcommand{\thefigure}{\thechapter.\arabic{figure}}
\DeclareCaptionFont{kaishu}{\kaishu}
\captionsetup[figure]{font=kaishu,labelsep=quad}

\renewcommand{\thetable}{\thechapter.\arabic{table}}
\DeclareCaptionFont{kaishu}{\kaishu}
\captionsetup[table]{font={kaishu},labelsep=quad,skip=2pt}

\tolerance=1
\emergencystretch=\maxdimen
\hyphenpenalty=10000
\hbadness=10000

\renewcommand{\theequation}{\arabic{chapter}.\arabic{equation}}

\newcommand{\unnumchapter}[1]{
  \chapter*{\vskip 10bp\textmd{#1} \vskip -6bp}
  % Link to the heading anchor created by hyperref.
  \addcontentsline{toc}{chapter}{#1}
  \setcounter{section}{0}
}

% 附录入口：让附录中的图、表、公式改用字母编号，与正文分开另行编号。
% \unnumchapter 用 \chapter*，不推进 chapter 也不复位计数器；若拿它当附录入口，
% 图、表、公式会继续沿用正文的编号（issue #8）。因此附录需要专用入口，
% 参考文献、致谢、结论等仍用 \unnumchapter。附录序号用独立计数器，与正文的
% chapter 计数无关：无论正文有几章，第一个附录都是 A。
% 编号规则（依据本科指导手册「正文中的编号」1.7 节）：
%   附录标题：附录A、附录B……
%   图、表：  A1、B2……（字母与数字之间不分隔）
%   公式：    A1、B2……（与图、表一致，与正文的 "章.序号" 不同）
\newcounter{zufe@appendix}
\newcommand{\zufeAppendix}[1]{%
  \stepcounter{zufe@appendix}%            附录序号 A、B、C……
  \renewcommand{\thechapter}{\Alph{zufe@appendix}}%
  \renewcommand{\thefigure}{\thechapter\arabic{figure}}%
  \renewcommand{\thetable}{\thechapter\arabic{table}}%
  \renewcommand{\theequation}{\thechapter\arabic{equation}}%
  % 结论、致谢用 \ctexset{section/number = \arabic{section}} 改写的是全局格式，
  % 若不在附录入口恢复，附录小节会显示为 1、2，与其子节的 A.1.1 不一致。
  \ctexset{section={number={\thechapter.\hspace{4bp}\arabic{section}}}}%
  \setcounter{section}{0}%
  \setcounter{figure}{0}%
  \setcounter{table}{0}%
  \setcounter{equation}{0}%
  \chapter*{\vskip 10bp\textmd{附录\thechapter~~~~#1} \vskip -6bp}%
  \addcontentsline{toc}{chapter}{附录\thechapter~~~~#1}%
}

% 学位相关的页面编排入口（供 main.tex 调用，使 main.tex 与学位类型无关）---------
% 封面：按本科或研究生选择封面
\newcommand{\zufeMakeCover}{\input{zufe-quarto-assets/misc/\zufeDegreeDir/cover}}

% 声明/授权页：本科仅在毕业论文（reportStyle=0）时输出，其余学位均输出
\newcommand{\zufeMakeStatement}{%
  \ifzufeBachelor
    \ifnum\reportStyle=0 \input{zufe-quarto-assets/misc/bachelor/statement}\fi
  \else
    \input{zufe-quarto-assets/misc/\zufeDegreeDir/statement}%
  \fi}

% 中英文扉页：仅硕士/博士
% 扉页文件内以 \setlength{\parindent}{0pt} 排自身版面，而这些文件是裸的 \input，
% 没有 titlepage 环境那样的分组，设置会泄漏到后续正文，把整篇论文的首行缩进清零。
% 这里用 \begingroup/\endgroup 把两页整体包住，扉页内部照常生效、出组即恢复。
\newcommand{\zufeMakeTitlePages}{%
  \ifzufeBachelor\else
    \begingroup
      \input{zufe-quarto-assets/misc/\zufeDegreeDir/titlepage_cn}%
      \input{zufe-quarto-assets/misc/\zufeDegreeDir/titlepage_en}%
    \endgroup
  \fi}

% 封底：仅硕士/博士，且匿名（盲审）版本不输出
% 封底整页为校名与联系方式，匿名时无法脱敏，直接不生成该页
\newcommand{\zufeMakeBackCover}{%
  \ifanony\else
    \ifzufeBachelor\else
      \input{zufe-quarto-assets/misc/\zufeDegreeDir/backcover}%
    \fi
  \fi}

% 是否输出致谢：本科专业实践报告（reportStyle!=0）与匿名（盲审）版本不输出，其余均输出
% 致谢普遍包含导师、同门与课题组信息，盲审版按惯例隐去
\newif\ifzufeIncludeAcknowledgement
\AtBeginDocument{%
  \ifanony
    \zufeIncludeAcknowledgementfalse
  \else
    \ifzufeBachelor
      \ifnum\reportStyle=0
        \zufeIncludeAcknowledgementtrue
      \else
        \zufeIncludeAcknowledgementfalse
      \fi
    \else
      \zufeIncludeAcknowledgementtrue
    \fi
  \fi
}
% 学位相关的页面编排入口--------------------------------------------------------------



\RequirePackage{algorithm,algpseudocode,float}
\RequirePackage{lipsum}

% 伪代码跨页-----------------------------------------------------------------------
\makeatletter
\renewcommand{\ALG@name}{算法}
\newenvironment{breakablealgorithm}
  {% \begin{breakablealgorithm}
   \begin{center}
     \refstepcounter{algorithm}% New algorithm
     \hrule height.8pt depth0pt \kern2pt% \@fs@pre for \@fs@ruled
     \renewcommand{\caption}[2][\relax]{% Make a new \caption
       {\raggedright\textbf{\ALG@name~\thealgorithm} ##2\par}%
       \ifx\relax##1\relax % #1 is \relax
         \addcontentsline{loa}{algorithm}{\protect\numberline{\thealgorithm}##2}%
       \else % #1 is not \relax
         \addcontentsline{loa}{algorithm}{\protect\numberline{\thealgorithm}##1}%
       \fi
       \kern2pt\hrule\kern2pt
     }
  }{% \end{breakablealgorithm}
     \kern2pt\hrule\relax% \@fs@post for \@fs@ruled
   \end{center}
  }
\makeatother
% 伪代码跨页-----------------------------------------------------------------------

\RequirePackage{listings}
% listings 只在词元之间换行。超长标识符要分段送入原输出器，保留行号和着色。
% 只在含超长词元的普通代码围栏分组内调用。
\makeatletter
\newcommand{\zufeWrapListing}{%
  \let\zufe@append\lst@Append
  \def\lst@Append{%
    \ifnum\lst@length>31\relax
      \lst@ifletter\lst@Output\else\lst@OutputOther\fi
    \fi
    \zufe@append}}
\makeatother
% 用来设置附录中代码的样式
\renewcommand\lstlistingname{代码}
\lstset{
    basicstyle          =   \sffamily,          % 基本代码风格
    keywordstyle        =   \bfseries,          % 关键字风格
    commentstyle        =   \rmfamily\itshape,  % 注释的风格，斜体
    stringstyle         =   \ttfamily,  % 字符串风格
    flexiblecolumns,                % 别问为什么，加上这个
    numbers             =   left,   % 行号的位置在左边
    showspaces          =   false,  % 是否显示空格，显示了有点乱，所以不现实了
    numberstyle         =   \zihao{-5}\ttfamily,    % 行号的样式，小五号，tt等宽字体
    showstringspaces    =   false,
    captionpos          =   t,      % 这段代码的名字所呈现的位置，t指的是top上面
    frame               =   lrtb,   % 显示边框
}

\lstdefinestyle{Python}{
    language        =   Python, % 语言选Python
    basicstyle      =   \zihao{-5}\ttfamily,
    numberstyle     =   \zihao{-5}\ttfamily,
    keywordstyle    =   \color{blue},
    keywordstyle    =   [2] \color{teal},
    stringstyle     =   \color{magenta},
    commentstyle    =   \color{red}\ttfamily,
    breaklines      =   true,   % 自动换行，建议不要写太长的行
    columns         =   fixed,  % 如果不加这一句，字间距就不固定，很丑，必须加
    basewidth       =   0.5em,
}

\lstdefinestyle{Java}{
    language        =   [AspectJ]Java, % 语言选Java
    basicstyle      =   \zihao{-5}\ttfamily,
    numberstyle     =   \zihao{-5}\ttfamily,
    keywordstyle    =   \color{blue},
    keywordstyle    =   [2] \color{teal},
    stringstyle     =   \color{magenta},
    commentstyle    =   \color{red}\ttfamily,
    breaklines      =   true,   % 自动换行，建议不要写太长的行
    columns         =   fixed,  % 如果不加这一句，字间距就不固定，很丑，必须加
    basewidth       =   0.5em,
}

\lstdefinestyle{C++}{
    language        =   c++, % 语言选Python
    basicstyle      =   \zihao{-5}\ttfamily,
    numberstyle     =   \zihao{-5}\ttfamily,
    keywordstyle    =   \color{blue},
    keywordstyle    =   [2] \color{teal},
    stringstyle     =   \color{magenta},
    commentstyle    =   \color{red}\ttfamily,
    breaklines      =   true,   % 自动换行，建议不要写太长的行
    columns         =   fixed,  % 如果不加这一句，字间距就不固定，很丑，必须加
    basewidth       =   0.5em,
}

\endinput
%%
%% End of file `zufe.cls'.
