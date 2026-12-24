from analyze import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import PercentFormatter
from scipy.ndimage import center_of_mass
import gzip
figdir=root/'figures'
ink='#13334a';teal='#007d79';blue='#245cb0';gold='#cb542b';muted='#567186'
font_manager.fontManager.addfont('C:/Windows/Fonts/msyh.ttc')
mpl.rcParams.update({'font.family':'Microsoft YaHei','axes.spines.right':False,'axes.spines.top':False,'axes.edgecolor':'#b6c8d1','font.size':11,'text.color':ink,'axes.labelcolor':ink,'xtick.color':muted,'ytick.color':muted,'axes.titlelocation':'left','axes.titleweight':'bold','axes.titlepad':11,'lines.linewidth':2.4,'legend.frameon':False,'legend.fontsize':9,'axes.unicode_minus':False})
def init(h=3.45):
    fig,ax=plt.subplots(1,2,figsize=(10.6,h),layout='constrained')
    for a in ax:
        a.set_axisbelow(True);a.grid(axis='y',color='#dbe6ed',lw=.7)
    return fig,*ax
def save(name):
    plt.savefig(figdir/(name+'.png'),dpi=220,facecolor='white');plt.close()
def mark(ax,names,xkey,ykey='receiver'):
    ax.scatter([float(pop[i][xkey]) for i in names],[float(pop[i][ykey]) for i in names],edgecolors=gold,color='white',s=36,lw=1.65,zorder=5,label='Zemax POP')
def opt(ax,cap,xlab,ylab='模式耦合效率'):
    ax.set(title=cap,xlabel=xlab,ylabel=ylab)
def ref(ax,v):
    ax.axhline(10**(-.05),ls='--',color=muted,lw=1)
    for x in (v,-v):ax.axvline(x,ls=':',color=muted,lw=1)
    ax.yaxis.set_major_formatter(PercentFormatter(1,0));ax.set_ylim(.2,1.03)
def plot_single(a,key,xlim,crit,title,xlab,pts,pk):
    x=np.linspace(-xlim,xlim,501)
    opt(a,title,xlab);ref(a,crit)
    y=eta(**{key:x}) if key!='point' else eta(sx_um=-4*x)
    a.plot(x,y,c=teal)
    if pts:mark(a,pts,pk)
    a.set_xlim(-xlim,xlim)
    a.text(.5,.12,'±'+format(crit,'.3f')+'  /  0.5 dB',transform=a.transAxes,ha='center',color=ink,fontsize=10)
def _draw_01_beam():
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.lines import Line2D
    from matplotlib.patches import Circle, Patch, Rectangle
    from mpl_toolkits.axes_grid1 import make_axes_locatable

    # 统一暗色光学台配色：冷青 = 解析高斯模型，暖琥珀 = Zemax POP
    bg_fig = '#0a101b'
    bg_ax = '#0e1624'
    bg_spot = '#0b111d'
    edge_dim = '#24364e'
    edge_axis = '#344c6b'
    grid_col = '#1a293d'
    txt_hi = '#f1f6fb'
    txt_mid = '#cbd7e4'
    txt_lo = '#89a0b8'
    cyan_line = '#72e8ff'
    cyan_soft = '#48cbe8'
    amber_fill = '#ff9a3d'
    amber_rim = '#fff4e0'
    amber_glow = '#ff7b24'
    glass_fill = '#7ec4ff'
    glass_edge = '#a8daff'

    beam_cmap = LinearSegmentedColormap.from_list(
        'gaussian_beam',
        [
            (0.00, (0.04, 0.16, 0.28, 0.00)),
            (0.06, (0.06, 0.28, 0.46, 0.16)),
            (0.135, (0.09, 0.42, 0.62, 0.38)),
            (0.45, (0.16, 0.66, 0.82, 0.62)),
            (0.80, (0.42, 0.88, 0.98, 0.80)),
            (1.00, (0.85, 0.99, 1.00, 0.90)),
        ],
    )
    spot_cmap = LinearSegmentedColormap.from_list(
        'pop_spot',
        [
            (0.00, bg_spot),
            (0.12, '#1d163b'),
            (0.32, '#621d5d'),
            (0.56, '#c23b4c'),
            (0.80, '#f69238'),
            (1.00, '#fff7dc'),
        ],
    )

    # 1. 解析高斯光束模型（严格沿用原光路参数与 ABCD 传递公式）
    L_um = 2.0 * F + 2400.0 + D0
    L_mm = L_um / 1000.0
    z_um = np.linspace(0.0, L_um, 1600)
    z_mm = z_um / 1000.0
    zr = np.pi * 5.2**2 / 1.55
    zz = np.minimum(z_um, L_um - z_um)
    q = F + 1j * zr
    q = 1.0 / (1.0 / q - 1.0 / F)
    w_um = np.where(
        zz < F,
        5.2 * np.sqrt(1.0 + (zz / zr) ** 2),
        np.sqrt(
            -1.55
            / np.pi
            / (
                1.0
                / (q + np.minimum(zz - F, 1200.0) / n0 + np.maximum(zz - F - 1200.0, 0.0))
            ).imag
        ),
    )

    # 截面归一化解析强度场 I(r, z) / I(0, z) = exp(-2 r^2 / w(z)^2)
    r_lim = 470.0
    r_grid = np.linspace(-r_lim, r_lim, 600)
    I_norm = np.exp(-2.0 * (r_grid[:, None] / w_um[None, :]) ** 2)

    # POP 离散采样点（S2-S5）
    x_pop = np.array([F, F + 1200.0, F + 1200.0 + D0, F + 2400.0 + D0]) / 1000.0
    w_pop = np.array([float(pop[f'S{j}']['wx_um']) for j in range(2, 6)])

    try:
        nom_wx = float(pop['nominal']['wx_um'])
    except (KeyError, TypeError, ValueError):
        nom_wx = None

    # 2. Zemax POP 像面归一化辐照度网格（严格保留原切片与归一化）
    grid = root / 'zemax_raw' / 'POP_1550.txt'
    M = np.loadtxt(
        grid if grid.exists() else grid.with_suffix('.txt.gz'),
        encoding='utf-16',
        skiprows=16,
    )
    iy, ix = np.unravel_index(M.argmax(), M.shape)
    M = M[iy - 29 : iy + 30, ix - 29 : ix + 30] / M.max()

    rc_local = {
        'font.family': 'Microsoft YaHei',
        'mathtext.fontset': 'dejavusans',
        'axes.unicode_minus': False,
        'axes.edgecolor': edge_axis,
        'axes.labelcolor': txt_mid,
        'xtick.color': txt_lo,
        'ytick.color': txt_lo,
        'text.color': txt_hi,
        'font.size': 10.5,
    }

    with plt.rc_context(rc_local):
        fig = plt.figure(figsize=(11.6, 4.70), facecolor=bg_fig)
        gs = fig.add_gridspec(
            1,
            2,
            width_ratios=[1.56, 1.0],
            left=0.072,
            right=0.932,
            bottom=0.145,
            top=0.815,
            wspace=0.21,
        )
        ax_beam = fig.add_subplot(gs[0, 0], facecolor=bg_ax)
        ax_spot = fig.add_subplot(gs[0, 1], facecolor=bg_spot)

        # -------------------- 左图：光束包络与 POP 采样点 --------------------
        ax_beam.set_axisbelow(True)
        ax_beam.grid(True, color=grid_col, lw=0.75, ls='-', zorder=0.5)
        ax_beam.axhline(0.0, color='#627e9c', lw=0.85, ls='-.', alpha=0.50, zorder=1.0)

        # 解析高斯光束截面归一化强度场
        ax_beam.imshow(
            I_norm,
            extent=(0.0, L_mm, -r_lim, r_lim),
            origin='lower',
            aspect='auto',
            cmap=beam_cmap,
            vmin=0.0,
            vmax=1.0,
            interpolation='bilinear',
            zorder=2.0,
        )

        # 两片 N-BK7 透镜（精确轴向区间 [4.0, 5.2] 与 [5.2+D0/1000, 6.4+D0/1000] mm）
        lens_h = 425.0
        lens_starts = (F / 1000.0, (F + 1200.0 + D0) / 1000.0)
        for lx in lens_starts:
            ax_beam.add_patch(
                Rectangle(
                    (lx, -lens_h),
                    1.2,
                    2.0 * lens_h,
                    facecolor=glass_fill,
                    alpha=0.12,
                    edgecolor='none',
                    zorder=2.8,
                )
            )
            ax_beam.vlines(
                [lx, lx + 1.2],
                -lens_h,
                lens_h,
                colors=glass_edge,
                lw=1.15,
                alpha=0.72,
                zorder=4.5,
            )
            ax_beam.hlines(
                [-lens_h, lens_h],
                lx,
                lx + 1.2,
                colors=glass_edge,
                lw=1.35,
                alpha=0.82,
                zorder=4.5,
            )
            ax_beam.text(
                lx + 0.6,
                492.0,
                'N-BK7',
                ha='center',
                va='center',
                fontsize=8.8,
                fontweight='bold',
                color='#9fd3ff',
                zorder=8.0,
            )

        # 解析模型 ±w(z) 包络线（柔和外发光 + 锐利主轮廓）
        for sign in (1.0, -1.0):
            ax_beam.plot(z_mm, sign * w_um, color=cyan_soft, lw=4.0, alpha=0.18, zorder=3.5)
            ax_beam.plot(z_mm, sign * w_um, color=cyan_line, lw=1.65, zorder=4.0)

            # Zemax POP 表面 S2-S5 采样点
            ax_beam.scatter(
                x_pop,
                sign * w_pop,
                s=130,
                color=amber_glow,
                alpha=0.26,
                edgecolors='none',
                zorder=6.0,
            )
            ax_beam.scatter(
                x_pop,
                sign * w_pop,
                s=48,
                facecolor=amber_fill,
                edgecolor=amber_rim,
                linewidths=1.35,
                zorder=7.0,
            )

        # S2-S5 错位标注，避免相邻透镜表面标签重叠
        pop_offsets = [(-7, 6, 'right'), (7, 6, 'left'), (-7, 6, 'right'), (7, 6, 'left')]
        for idx, (xp, wp, (dx, dy, ha)) in enumerate(zip(x_pop, w_pop, pop_offsets), start=2):
            ax_beam.annotate(
                f'S{idx}',
                xy=(xp, wp),
                xytext=(dx, dy),
                textcoords='offset points',
                ha=ha,
                va='bottom',
                fontsize=9.0,
                fontweight='bold',
                color='#ffd3a3',
                zorder=8.0,
            )

        # 准直段跨度标尺
        c_left, c_right = lens_starts[0] + 1.2, lens_starts[1]
        c_mid = 0.5 * (c_left + c_right)
        ax_beam.annotate(
            '',
            xy=(c_right - 0.15, 492.0),
            xytext=(c_left + 0.15, 492.0),
            arrowprops=dict(arrowstyle='<->', color='#7a95b3', lw=1.0, shrinkA=0, shrinkB=0),
            zorder=7.5,
        )
        ax_beam.text(
            c_mid,
            492.0,
            rf' 准直段  $D_0 = {D0 / 1000.0:.2f}$ mm ',
            ha='center',
            va='center',
            fontsize=8.9,
            color=txt_mid,
            bbox=dict(facecolor=bg_ax, edgecolor='none', pad=1.8),
            zorder=8.0,
        )

        # 发射端面与接收像面束腰指示
        for x_end in (0.0, L_mm):
            ax_beam.vlines(x_end, -85.0, 85.0, colors=cyan_line, lw=0.95, ls=':', alpha=0.55, zorder=5.0)
            ax_beam.scatter([x_end], [0.0], s=22, color='#dff9ff', edgecolor=cyan_line, lw=0.9, zorder=5.5)

        ax_beam.annotate(
            '发射端面\n' + r'$w_0 = 5.2$ µm',
            xy=(0.04, -22.0),
            xytext=(0.42, -330.0),
            ha='left',
            va='center',
            fontsize=8.8,
            color=txt_mid,
            linespacing=1.28,
            arrowprops=dict(arrowstyle='-', color='#5a7594', lw=0.85, connectionstyle='arc3,rad=-0.16'),
            zorder=8.0,
        )
        ax_beam.annotate(
            '接收像面\n' + rf'$L = {L_mm:.2f}$ mm',
            xy=(L_mm - 0.04, -22.0),
            xytext=(L_mm - 0.42, -330.0),
            ha='right',
            va='center',
            fontsize=8.8,
            color=txt_mid,
            linespacing=1.28,
            arrowprops=dict(arrowstyle='-', color='#5a7594', lw=0.85, connectionstyle='arc3,rad=0.16'),
            zorder=8.0,
        )

        # 左图图例（明确区分解析模型、POP 采样与透镜介质）
        handles = [
            Line2D([0], [0], color=cyan_line, lw=2.0, label=r'解析包络 $\pm w(z)$ ($1/e^2$)'),
            Line2D(
                [0],
                [0],
                marker='o',
                ls='none',
                ms=6.6,
                mfc=amber_fill,
                mec=amber_rim,
                mew=1.3,
                label='Zemax POP (S2–S5)',
            ),
            Patch(facecolor=glass_fill, alpha=0.22, edgecolor=glass_edge, lw=1.1, label='N-BK7 透镜 (1.2 mm)'),
        ]
        leg = ax_beam.legend(
            handles=handles,
            loc='lower center',
            bbox_to_anchor=(0.5, 0.015),
            ncol=3,
            frameon=True,
            facecolor='#0a101b',
            edgecolor=edge_dim,
            framealpha=0.90,
            fontsize=8.6,
            handlelength=1.7,
            handletextpad=0.5,
            columnspacing=1.2,
            borderpad=0.38,
        )
        for text in leg.get_texts():
            text.set_color(txt_mid)

        ax_beam.set_xlim(-0.45, L_mm + 0.45)
        ax_beam.set_ylim(-550.0, 565.0)
        ax_beam.set_xticks([0, 4, 8, 12, 16])
        ax_beam.set_yticks([-400, -200, 0, 200, 400])
        ax_beam.set_xlabel('距发射端面 (mm)', fontsize=10.8, labelpad=7)
        ax_beam.set_ylabel(r'光束半径  $\pm w$ (µm)', fontsize=10.8, labelpad=6)
        ax_beam.set_title('光束包络与 POP 采样点', loc='left', fontsize=13.2, fontweight='bold', color=txt_hi, pad=22)
        ax_beam.text(
            0.0,
            1.028,
            r'解析高斯模型 (截面归一化强度场，$\lambda = 1550$ nm)  ·  Zemax POP 表面 S2–S5',
            transform=ax_beam.transAxes,
            ha='left',
            va='bottom',
            fontsize=8.9,
            color=txt_lo,
        )

        # -------------------- 右图：像面光斑 · Zemax POP --------------------
        ax_spot.grid(False)
        ext = 18.4375
        im = ax_spot.imshow(
            M,
            extent=(-ext, ext, -ext, ext),
            origin='lower',
            cmap=spot_cmap,
            vmin=0.0,
            vmax=1.0,
            interpolation='bilinear',
            zorder=2.0,
        )
        ax_spot.set_aspect('equal')

        # 断续光学十字准星（避开中心光斑）
        for s0, s1 in ((-ext, -9.2), (9.2, ext)):
            ax_spot.plot([s0, s1], [0.0, 0.0], color='#7c96b2', lw=0.75, alpha=0.42, zorder=3.0)
            ax_spot.plot([0.0, 0.0], [s0, s1], color='#7c96b2', lw=0.75, alpha=0.42, zorder=3.0)

        # 理论 SMF-28 模场参考圆（r = 5.2 µm）
        ax_spot.add_patch(
            Circle((0.0, 0.0), 5.2, facecolor='none', edgecolor=bg_fig, lw=2.8, alpha=0.50, zorder=4.8)
        )
        ax_spot.add_patch(
            Circle((0.0, 0.0), 5.2, facecolor='none', edgecolor=cyan_line, ls='--', lw=1.55, zorder=5.0)
        )

        # 参考圆指引标注
        r_pt = 5.2 * np.cos(np.pi / 4.0)
        ax_spot.annotate(
            'SMF-28 模场\n' + r'$w_0 = 5.2$ µm',
            xy=(r_pt, r_pt),
            xytext=(16.8, 16.4),
            ha='right',
            va='top',
            fontsize=8.8,
            color='#9af0ff',
            linespacing=1.25,
            arrowprops=dict(arrowstyle='->', color=cyan_line, lw=1.0, shrinkA=2, shrinkB=2),
            zorder=7.0,
        )

        # POP 像面网格读数角标
        badge_txt = (
            rf'POP 网格  $w_x = {nom_wx:.3f}$ µm'
            if nom_wx is not None
            else r'Zemax POP  $59\times59$ 网格'
        )
        ax_spot.text(
            -16.8,
            -16.5,
            badge_txt,
            ha='left',
            va='bottom',
            fontsize=8.6,
            color='#f9d7b0',
            bbox=dict(facecolor='#0a101b', edgecolor=edge_dim, alpha=0.82, boxstyle='round,pad=0.28'),
            zorder=7.0,
        )

        ax_spot.set_xlim(-ext, ext)
        ax_spot.set_ylim(-ext, ext)
        ax_spot.set_xticks([-16, -8, 0, 8, 16])
        ax_spot.set_yticks([-16, -8, 0, 8, 16])
        ax_spot.set_xlabel('X (µm)', fontsize=10.8, labelpad=7)
        ax_spot.set_ylabel('Y (µm)', fontsize=10.8, labelpad=4)
        ax_spot.set_title('像面光斑 · Zemax POP', loc='left', fontsize=13.2, fontweight='bold', color=txt_hi, pad=22)
        ax_spot.text(
            0.0,
            1.028,
            rf'归一化辐照度 ($z = {L_mm:.2f}$ mm)  ·  虚线为理论 $1/e^2$ 模场',
            transform=ax_spot.transAxes,
            ha='left',
            va='bottom',
            fontsize=8.9,
            color=txt_lo,
        )

        # 等高色条，并标出 1/e^2 强度基准
        divider = make_axes_locatable(ax_spot)
        cax = divider.append_axes('right', size='5.6%', pad=0.11)
        cb = fig.colorbar(im, cax=cax)
        e2 = float(np.exp(-2.0))
        cb.set_ticks([0.0, e2, 0.5, 1.0])
        cb.set_ticklabels(['0', r'$1/e^2$', '0.5', '1.0'])
        cb.ax.axhline(e2, color=cyan_line, lw=1.45, zorder=5)
        cb.ax.tick_params(labelsize=8.8, colors=txt_lo, length=3.0, width=0.8, pad=3)
        cb.ax.get_yticklabels()[1].set_color(cyan_line)
        cb.set_label('归一化辐照度', fontsize=10.0, color=txt_mid, labelpad=6)
        cb.outline.set_edgecolor(edge_axis)
        cb.outline.set_linewidth(0.85)

        # 统一两幅面板的仪表框线与刻度风格
        for ax in (ax_beam, ax_spot):
            for side in ('top', 'right', 'bottom', 'left'):
                ax.spines[side].set_visible(True)
                ax.spines[side].set_color(edge_axis if side in ('bottom', 'left') else edge_dim)
                ax.spines[side].set_linewidth(0.95 if side in ('bottom', 'left') else 0.75)
            ax.tick_params(direction='out', length=3.6, width=0.85, labelsize=9.3, colors=txt_lo)

        fig.savefig(figdir / '01_Beam.png', dpi=240, facecolor=bg_fig)
        plt.close(fig)


_draw_01_beam()
del _draw_01_beam
fig,a,b=init()
plot_single(a,'rx_um',6,1.764,'接收端横移  /  X 与 Y 曲线重合','单轴偏移 (µm)',['X1','X2','X4'],'X_um')
plot_single(b,'z_um',120,38.288,'接收端离焦  /  沿光轴移动','端面轴向偏移 (µm)',['Z-50','Z-20','Z20','Z50'],'Z_um')
save('02_Position')
fig,a,b=init()
plot_single(a,'gx_deg',5,1.845,'接收光纤绕端面中心转动','倾角 (°)',['T1','T2','T3'],'tiltY_deg')
plot_single(b,'point',1.5,.441,'发射偏心引起的准直束指向变化','等效指向角 (mrad)',None,None)
b.scatter([-.25,-.5,-1],[float(pop[i]['receiver']) for i in ('SX1','SX2','SX4')],edgecolors=gold,color='white',s=36,lw=1.65,zorder=5)
save('03_Angle')
fig,a,b=init()
x=np.linspace(-200,200,401)
for fixed,label,c in [(False,'共架',teal),(True,'光纤固定',blue)]:
    a.plot(x,eta(gap_um=x,fixed=fixed),color=c,label=label)
mark(a,['G-200','G200','fixed'],'gap_um')
opt(a,'透镜间距与装配方式','间距变化 (µm)')
a.yaxis.set_major_formatter(PercentFormatter(1,0));a.set_ylim(0,1.06);a.legend(loc='lower center',ncol=3,columnspacing=.7,handlelength=1)
scr=list(csv.DictReader((data/'sensitivity.csv').open(encoding='utf-8-sig')))
values=[float(scr[i]['removed_mean_dB']) for i in [0,1,4,2,3,5,6,7]]
y=np.arange(8)
b.barh(y,values,color=[teal]*2+[blue]*6,height=.64)
b.set_yticks(y,labels=['接收 X','接收 Y','端面 Z','发射 X','发射 Y','倾角 X','倾角 Y','纯间距'])
for j,v in enumerate(values):b.text(v+.002,j,f'{v:.4f}' if v>.00001 else '< 0.0001',va='center',fontsize=9)
b.invert_yaxis();b.set_xlim(0,.128);b.grid(False)
opt(b,'共架基线的单项敏感度','消除单项误差后的平均损耗降幅 (dB)','')
save('04_Gap_and_rank')
fig,a,b=init(3.6)
with gzip.open(data/'mc_samples.csv.gz','rt') as stream:L=np.loadtxt(stream,delimiter=',',skiprows=1,usecols=range(8,13))
for j,label,c in [(0,'共架基线',blue),(1,'共架建议',teal),(3,'分架建议预算',gold)]:
    v=L[:,j]
    if j!=3:
        a.hist(v,bins=np.arange(0,1.53,.03),weights=np.ones(len(v))/len(v),histtype='stepfilled',color=c,alpha=.65,label=label)
    v=np.sort(v)
    b.plot(v,np.arange(1,len(v)+1)/len(v),label=label,c=c)
    b.scatter(.5,(v<=.5).mean(),c=c,zorder=4)
for ax in (a,b):
    ax.axvline(.5,lw=1.2,ls='--',c=ink);ax.yaxis.set_major_formatter(PercentFormatter(1,0));ax.set_xlim(0,1.5)
opt(a,'损耗分布  /  组距 0.03 dB','附加损耗 (dB)','样本占比')
opt(b,'不同门槛下的通过率','附加损耗上限 (dB)','累计通过率')
a.legend();b.legend(loc='lower right');b.set_ylim(0,1.07)
save('05_Monte_Carlo')
fig,a,b=init(3.2)
W=np.loadtxt(data/'wavelength.csv',delimiter=',',skiprows=1)
for ax,j,title,ylab in [(a,3,'最佳焦面相对标称端面的移动量','近轴焦移 (µm)'),(b,8,'固定端面  /  Zemax POP','模式耦合效率')]:
    ax.plot(W[:,0],W[:,j],'-o',c=teal);opt(ax,title,'工作波长 (nm)',ylab)
    ax.set_xticks([1310,1390,1490,1550,1610])
a.axhline(0,c=muted,lw=.8);b.yaxis.set_major_formatter(PercentFormatter(1,0))
save('06_Spectrum')
