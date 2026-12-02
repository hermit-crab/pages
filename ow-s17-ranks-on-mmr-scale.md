<img src='!ranks-on-mmr.png' width=950>

# Ranks on the MMR scale (Standard Normal)
# 20 Jul 2025 (edited 13 Nov 2026) {.page-date}

This is an approximation of rank thresholds laid against Standard Normal scale. Created by running the PPF function over the percentages inside the recent blogpost. The strip sizes you can imagine as travel distances to reach any particular rank (that is, given constant winrate, perfect matchmaking and no modifiers). The area under curve for each tier is what emerges into the barchart in the blogpost, and you can estimate population within the subdivisions by constraining to their bounds as well. Here's an [extended version](!many-seasons.png) with older data.

Couple assumptions this graph comes with:

- Perfect normality. I'm no dev so I've no clue how close their curve matches the perfect one. It should be close if things are working as expected however (edit: don't be so sure about that). The only time I know of them sharing such was December 20, 2022 [blogpost](https://news.blizzard.com/en-us/article/23896785/overwatch-2-developer-blog-matchmaker-and-competitive-deep-dive-part-1), it has QP curve for that time ([here it is](==<img src='!qp-and-std.png'>) with perfect one overlaid for comparison). A little skewed but then again it was QP and soon after OW2 launch.
- Uniform subdivisions split. I very much doubt they micromanage subdivision thresholds or have a non-linear mapping, such would create unnecessary work for them and inconsistency in rank gains for the player within same tier. For Bronze I believe they used to do that and maybe still do tho. This assumption is irrelevant to outer tier boundaries.
- Less precision at the edges. We only know that Champ is "<0.01" and "1 pixel" in older data, this is a little too rough for PPF to give adequate output. I just set it to "0.01" exactly. And since we don't know the "visible" bottom of Bronze and top of Champ I just picked values that represent their subdivision widths halfway adequately.

Notes:

- This graph might have you believe that current average is at Platinum 5. It likely is but not necessarily. Depending on the real distribution could still be in Gold or right on the edge.
- The main progression from the past I notice is the push to uniformity in widths. It makes sense in the context of S9 ranked rework and the "percentage bars" that came with it. You generally want rank gains to be consistent across tiers as much as possible to reduce confusion and subjectivity "hey why do I earn much more/less now that I'm in rank X ???".
- As for positions I would prefer either Gold+Plat perfectly separated by mean and sized same or the Gold to remain the "Gold Standard" mean which is been the case since forever.

[code](https://colab.research.google.com/drive/1zke3X14a-HZsQz7U0OAO3VducdN2kuin?usp=sharing) ([raw ipynb](!OW2_MMR_Scale.ipynb) if colab is down)
