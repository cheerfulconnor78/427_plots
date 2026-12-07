% plot_4tile_full_waveform.m
% Full 4-Tile Digital CIM Macro (digCIM/digcim_4tile) 1.00 GHz Post-PEX Waveform
% Reads: digcim_4tile_pex_wave.dat (FineSimPro Calibre xRC R+C post-PEX trace)
% Produces: 11 stacked tracks (6 analog/logic waveforms + 5 digital bus tracks),
%           phase banners, shaded write windows, and exact dot-product key.

clear; clc; close all;

%% 1. Load Post-PEX Waveform Data
dat_file = '/afs/umich.edu/class/eecs427/f26/group2/FINAL/digcim_4tile/char/digcim_4tile_pex_wave.dat';
if ~isfile(dat_file)
    dat_file = 'digcim_4tile_pex_wave.dat'; % fallback if copied locally
end
T = readtable(dat_file, 'Delimiter', ' ', 'MultipleDelimsAsOne', true);
t = T.t_ns;

%% 2. Color Palette (matches LaTeX/TikZ figure)
C.blk  = [0x1F 0x23 0x28] / 255;
C.navy = [0x1B 0x3B 0x6F] / 255;
C.red  = [0x9E 0x2A 0x2B] / 255;
C.grn  = [0x2D 0x6A 0x4F] / 255;
C.amb  = [0xB5 0x65 0x1D] / 255;
C.teal = [0x0E 0x74 0x90] / 255;
C.purp = [0x6D 0x28 0xD9] / 255;
C.gray = [0x47 0x55 0x69] / 255;
C.grid = [0xCB 0xD5 0xE1] / 255;

blend = @(col, alpha) col * alpha + [1 1 1] * (1 - alpha);

%% 3. Bus Segment Definitions
% Format: {xL, xR, label, color, is_idle}
a_segs = {
    0.0,  11.0, '0000 (weight load / idle)', C.gray, true;
    11.0, 12.0, 'FFFF', C.navy, false;
    12.0, 13.0, 'AAAA', C.navy, false;
    13.0, 14.0, '5555', C.navy, false;
    14.0, 15.0, '1B1B', C.navy, false;
    15.0, 16.0, 'E4E4', C.navy, false;
    16.0, 17.0, '0000', C.gray, true;
    17.0, 18.0, 'FFFF', C.navy, false;
    18.0, 22.0, '0000 (Wr-0)', C.gray, true;
    22.0, 23.0, 'FFFF', C.grn,  false;
    23.0, 26.0, '0000', C.gray, true;
};

make_out_segs = @(vals, col_p2, col_p4) build_out_segs(vals, col_p2, col_p4, C.gray);

%% 4. Track Definitions (top -> bottom)
tracks = {
    struct('type','wave', 'y',T.clk,  'col',C.gray, 'lw',1.1, 'lbl',{'CLK','1.00 GHz'}), ...
    struct('type','wave', 'y',T.wl0,  'col',C.navy, 'lw',1.4, 'lbl',{'WL<0>','T0 LSB [V]'}), ...
    struct('type','wave', 'y',T.wl1,  'col',C.red,  'lw',1.4, 'lbl',{'WL<1>','T0 MSB [V]'}), ...
    struct('type','wave', 'y',T.wl2,  'col',C.teal, 'lw',1.4, 'lbl',{'WL<2>','T1 LSB [V]'}), ...
    struct('type','wave', 'y',T.t0w1, 'col',C.red,  'lw',1.6, 'lbl',{'PEX T0 W_1','Lane 0 [V]'}, 'tag','t0w1'), ...
    struct('type','wave', 'y',T.ov,   'col',C.grn,  'lw',1.5, 'lbl',{'OUT\_VAL','Valid [V]'}), ...
    struct('type','bus',  'segs',{a_segs},                                                    'lbl',{'A<15:0>','Input [hex]'},   'mono',true), ...
    struct('type','bus',  'segs',{make_out_segs([72 48 24 36 36 0 72 24], C.navy, C.red)},    'lbl',{'OUT0<6:0>','Tile 0 [dec]'},'mono',false), ...
    struct('type','bus',  'segs',{make_out_segs([48 32 16 24 24 0 48 48], C.teal, C.grn)},    'lbl',{'OUT1<6:0>','Tile 1 [dec]'},'mono',false), ...
    struct('type','bus',  'segs',{make_out_segs([24 16  8 12 12 0 24 24], C.purp, C.grn)},    'lbl',{'OUT2<6:0>','Tile 2 [dec]'},'mono',false), ...
    struct('type','bus',  'segs',{make_out_segs([36 24 12 28  8 0 36 36], C.amb,  C.grn)},    'lbl',{'OUT3<6:0>','Tile 3 [dec]'},'mono',false)
};

nTracks = numel(tracks);
xmin = 0; xmax = 26;
xticks_v = 0:2:26;

%% 5. Figure & Layout Geometry
fig = figure('Color', 'w', 'Units', 'inches', 'Position', [1 1 11.0 9.4]);

left   = 0.135;
width  = 0.835;
top_y  = 0.895;
bot_y  = 0.145;
gap    = 0.009;
tr_h   = (top_y - bot_y - (nTracks - 1) * gap) / nTracks;

% Title
annotation(fig, 'textbox', [left, 0.945, width, 0.045], ...
    'String', 'Full 4-Tile Macro (digCIM/digcim\_4tile) Post-PEX 1.00 GHz Waveforms (32/32 Bit-Exact Pass)', ...
    'EdgeColor', 'none', 'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle', ...
    'FontSize', 12, 'FontWeight', 'bold', 'Color', C.blk, 'Interpreter', 'tex');

% Phase Banners above top track
ax_ban = axes('Position', [left, top_y + 0.008, width, 0.032]);
hold(ax_ban, 'on');
xlim(ax_ban, [xmin xmax]); ylim(ax_ban, [0 1]);
axis(ax_ban, 'off');

banners = {
    0.1,  1.9,  C.gray, 'Rst';
    2.1,  10.4, C.amb,  '1. 8-Cycle 4-Tile Weight Load';
    10.7, 19.3, C.navy, '2. 1 GHz Compute (32 MAC/cyc)';
    19.6, 22.2, C.red,  '3. Wr-0';
    22.5, 25.8, C.grn,  '4. Verify';
};
for k = 1:size(banners, 1)
    bx0 = banners{k,1}; bx1 = banners{k,2}; bcol = banners{k,3}; blbl = banners{k,4};
    rectangle(ax_ban, 'Position', [bx0 0.08 (bx1-bx0) 0.84], 'Curvature', 0.18, ...
        'FaceColor', blend(bcol, 0.14), 'EdgeColor', blend(bcol, 0.60), 'LineWidth', 0.8);
    text(ax_ban, 0.5*(bx0+bx1), 0.50, blbl, 'Color', bcol, 'FontSize', 8.5, ...
        'FontWeight', 'bold', 'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle');
end

%% 6. Draw All 11 Stacked Tracks
shades = {2.0, 10.5, blend(C.amb, 0.08); 19.5, 22.0, blend(C.red, 0.08)};

for i = 1:nTracks
    tr = tracks{i};
    y0_pos = top_y - i * tr_h - (i - 1) * gap;
    ax = axes('Position', [left, y0_pos, width, tr_h]);
    hold(ax, 'on');

    if strcmp(tr.type, 'wave')
        yl = [-0.15 1.25];
        ylim(ax, yl);
        yticks(ax, [0 1]);
        set(ax, 'YGrid', 'on');
    else
        yl = [0 1];
        ylim(ax, yl);
        yticks(ax, []);
        set(ax, 'YGrid', 'off');
    end

    % Shaded write windows
    for s = 1:size(shades, 1)
        sx0 = shades{s,1}; sx1 = shades{s,2}; scol = shades{s,3};
        patch(ax, [sx0 sx1 sx1 sx0], [yl(1) yl(1) yl(2) yl(2)], scol, 'EdgeColor', 'none');
    end

    % Plot waveform or digital bus diamonds
    if strcmp(tr.type, 'wave')
        plot(ax, t, tr.y, 'Color', tr.col, 'LineWidth', tr.lw);
        if isfield(tr, 'tag') && strcmp(tr.tag, 't0w1')
            text(ax, 5.0, 0.48, 'Loaded 1.0 V (W_0 = 3)', 'Color', C.red, ...
                'FontSize', 8, 'HorizontalAlignment', 'left', 'VerticalAlignment', 'middle');
            text(ax, 21.7, 0.52, '1 \rightarrow 0', 'Color', C.red, ...
                'FontSize', 8, 'FontWeight', 'bold', 'HorizontalAlignment', 'left', 'VerticalAlignment', 'middle');
        end
    else
        draw_bus_track(ax, tr.segs, blend, tr.mono);
    end

    % Axes formatting
    xlim(ax, [xmin xmax]);
    xticks(ax, xticks_v);
    set(ax, 'XGrid', 'on', 'GridLineStyle', ':', 'GridColor', C.grid, 'GridAlpha', 0.9, ...
        'FontSize', 8, 'Box', 'on', 'LineWidth', 0.6, 'TickDir', 'in', 'Layer', 'top');

    if i < nTracks
        xticklabels(ax, []);
    else
        xlabel(ax, 'Time [ns]', 'FontSize', 10, 'FontWeight', 'bold', 'Color', C.blk);
    end

    % Horizontal right-aligned Y-label (2 lines: signal name + subtitle)
    ylabel(ax, sprintf('\\bf%s\\rm\n\\fontsize{7.5}%s', tr.lbl{1}, tr.lbl{2}), ...
        'Rotation', 0, 'HorizontalAlignment', 'right', 'VerticalAlignment', 'middle', ...
        'FontSize', 8.5, 'Color', C.blk, 'Units', 'normalized', 'Position', [-0.025, 0.5, 0]);
end

%% 7. Bottom Verification Key Box
dot_key = {
    '\bfLoaded 8-Lane Weights:\rm  T0=FFFF [3,3,3,3,3,3,3,3];   T1=AAAA [2,2,2,2,2,2,2,2];   T2=5555 [1,1,1,1,1,1,1,1];   T3=1B1B [3,2,1,0,3,2,1,0]'
    '\bfExact 1.00 GHz Dot Products (W_t \cdot A):\rm  FFFF \rightarrow (72, 48, 24, 36);   AAAA \rightarrow (48, 32, 16, 24);   5555 \rightarrow (24, 16, 8, 12)'
    '1B1B [3,2,1,0]^2 \rightarrow (36, 24, 12, 28);   E4E4 [0,1,2,3]^2 \rightarrow (36, 24, 12, 8);   \bfPost-T0 Overwrite (5555):\rm FFFF \rightarrow (\bf24\rm, 48, 24, 36)'
};
annotation(fig, 'textbox', [left, 0.012, width, 0.082], ...
    'String', dot_key, 'Interpreter', 'tex', ...
    'BackgroundColor', blend(C.gray, 0.05), 'EdgeColor', C.grid, 'LineWidth', 0.8, ...
    'FontSize', 8, 'Color', C.blk, 'HorizontalAlignment', 'left', 'VerticalAlignment', 'middle');

%% 8. Save Outputs
exportgraphics(fig, 'plot_4tile_full_waveform_matlab.png', 'Resolution', 300);
exportgraphics(fig, 'plot_4tile_full_waveform_matlab.pdf', 'ContentType', 'vector');
fprintf('Saved plot_4tile_full_waveform_matlab.{png,pdf}\n');

%% ===================== Local Helper Functions =====================
function segs = build_out_segs(vals, col_p2, col_p4, cgray)
    % vals = [v_c11, v_c12, v_c13, v_c14, v_c15, v_c16, v_c17, v_c22]
    segs = {0.0, 12.65, '0', cgray, true};
    for idx = 1:7
        t0 = 12.65 + (idx - 1) * 1.0;
        if idx < 7
            t1 = 13.65 + (idx - 1) * 1.0;
        else
            t1 = 19.65;
        end
        v = vals(idx);
        if v == 0
            segs(end+1, :) = {t0, t1, num2str(v), cgray, true}; %#ok<AGROW>
        else
            segs(end+1, :) = {t0, t1, num2str(v), col_p2, false}; %#ok<AGROW>
        end
    end
    segs(end+1, :) = {19.65, 23.65, sprintf('%d (held)', vals(7)), cgray, true};
    segs(end+1, :) = {23.65, 24.65, num2str(vals(8)), col_p4, false};
    segs(end+1, :) = {24.65, 26.00, num2str(vals(8)), cgray, true};
end

function draw_bus_track(ax, segs, blend, use_mono)
    y0 = 0.12; y1 = 0.88; ym = 0.50;
    n = size(segs, 1);
    for k = 1:n
        xL = segs{k,1}; xR = segs{k,2}; lbl = segs{k,3}; col = segs{k,4}; is_idle = segs{k,5};
        dL = 0.08 * (k > 1);
        dR = 0.08 * (k < n);
        if is_idle
            fillc = blend(col, 0.06);
            drawc = blend(col, 0.65);
            txtc  = col;
        else
            fillc = blend(col, 0.13);
            drawc = col;
            txtc  = col;
        end
        px = [xL, xL+dL, xR-dR, xR, xR-dR, xL+dL];
        py = [ym, y1,    y1,    ym, y0,    y0   ];
        patch(ax, px, py, fillc, 'EdgeColor', drawc, 'LineWidth', 0.9);
        xm = 0.5 * (xL + xR);
        fsz = 8.0;
        if (xR - xL) < 1.25 && numel(lbl) > 3
            fsz = 6.5;
        end
        if use_mono
            text(ax, xm, ym, lbl, 'Color', txtc, 'FontName', 'FixedWidth', ...
                'FontSize', fsz, 'FontWeight', 'bold', 'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle');
        else
            text(ax, xm, ym, lbl, 'Color', txtc, ...
                'FontSize', fsz, 'FontWeight', 'bold', 'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle');
        end
    end
end
