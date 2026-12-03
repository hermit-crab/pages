<video style='max-width:100%' src='!ow-rank-sim.mp4' poster='resources/rank-follow-skill/ow-rank-sim.png' controls></video>

<script>
const video = document.querySelector('video');
video.removeAttribute('controls');
video.addEventListener('mouseenter', () => video.setAttribute('controls', ''));
video.addEventListener('mouseleave', () => video.removeAttribute('controls'));
</script>

# How Rank follows Skill in an Overwatch-like ranking system
# 02 Dec 2026 {.page-date}

I had an idea to explore and visualize dynamics between a persons true underlying skill and their competitive [Rank (MMR)](=rank-mmr) in a game like Overwatch. In Elo-based systems (which Overwatch ranking _seems_ to be) Rank is a noisy estimate of skill. Behaviour of this estimate typically _resembles_ a "random walk", a number that somewhat follows truth, sometime wonders left sometime wonders right but not too far. It would be interesting to tune a system like that to be as close as possible (within reason) to Overwatch and do some simulations to understand and graph some properties of this pseudo-random walk.

The [video in the title](!ow-rank-sim.mp4) is the result of this simulation. It really boils down to just the final frame of it. That's where you see the mean line, 99%, 95%, 68% bands and the error ([expanded view](==<img src='!variants/main.png'>)). Rough description of the algorithm is as follows:

# Step 1: Distributing the population #dropdown
- Initialize ranking system with parameters tuned to resemble Overwatch competitive.
- Initialize 30k players.
    - For each player [pick (draw)](=draw-normal) their true skill from Standard Normal distribution. This is our underlying truth for this player.
    - For each player assign their [MMR at 0 with uncertainty 1](=mmr-at-0).
    - For each player initialize their [activity model](=activity-model-note).
- Begin activity season.
- Create a fair match. Pick N players of similar MMR, distribute them between 2 teams so that the difference between team MMR sums is minimal.
    - Available player pool at any given moment is governed by players activity models.
    - Truth is not seen here.
    - Initial matches are horrid of course because system knows nothing yet.
- Play a match.
    - Truth is seen here. Rank and individual rank uncertainties are not.
    - [Performance](=performance-1) noise comes into play.
    - Calculate true probability. Given our expectations of possible performance variances we derive probability for Team A winning.
    - Draw a random _Uniform_ number between 0 and 100. Is it smaller than Team A win probability? Team A won (lost otherwise). A biased coin flip.
    - Alternatively [draw actual performances](=draw-performance) and compare them.
- Rank the match and update players.
    - Ranking system sees who won and who lost. It then [nudges MMR of each player](=mmr-nudge) towards values that are more likely given this evidence. It also shrinks each player individual uncertainties, or rather it becomes more certain about their standing in light of new evidence (up to a limit tuned by us).
- Make another match and keep making and playing until all players played their required matches for this season.
- Stop or run another activity season until players are adequately distributed and ranking system predictive power plateaus.

What it [looks like](=distribute-anim).
#dropdown

# Step 2: Ranking an improving player through population #dropdown
- Load in the distributed population.
- Initialize new individual player with some low true skill and equivalent low MMR.
    - For uncertainty assign some ["calibrated" value](=calibrated-uncertainty).
    - Decide how many matches our subject will play per season and for how many seasons.
    - Decide what true skill our subject will reach by simulation end, and what path (curve) he follows to reach it.
    - This is our [established](=established-player) subject player of low rank who began his improvement.
- Do the matchmaking and match simulations same as in the distributing step.
    - When we create a match that does not contain our subject - only pretend it was played but don't bother simulating and ranking it ([why not?](=why-frozen)).
    - After every Nth match that contains our subject - move subjects true skill a notch according to our selected improvement curve.
- Run for the amount of seasons we assigned to our subject.
- Run for a single extra season with no further skill improvement just for reference.
# dropdown

Couple terms used in this page: [SBMM](=sbmm), [Elo / Elo-based](=elo-based), [Tier / Division](=tier-division), [OW1 / OW2](=ow1ow2), [Normal (Gaussian)](=gaussian)\
Disclaimer to those in the know: [Normal vs Logistic](=normal-bells-vs-logit)

# Estimates and Choices
Most details of the sim design require a not so obvious number picked or choice to be made. Below I'll list a few of those choices and what estimates I made to inform them. Whenever I had doubts I'd rerun the sim with a different approach to see how that changes things. Check [sim variants](#sim-variants) section for those.

# Choice: Ranking system selection #dropdown
So for public ranking systems, what is available? First, what kinda game is this for? A 2 team game, symmetric team sizes, binary outcome, [in-match events](=in-match-perf) are ignored by the ranking (reportedly and seemingly). Very straightforward setup for which a modified Elo or Glicko are [often used](==Many Valve and other games stated publically to use them for example.) as well as more advanced TrueSkill and [Weng&Lin](=wenglin).

- Elo and Glicko are 1v1, extending them would add many other assumptions to make and contend with.
- Glicko is also said to work best with "rating periods" opposed to rating every single match right away and I'm not patient enough to deal with what implications that could have.
- TrueSkill supports NvN teams by default, quite well known, not too complicated parametrization.
- Weng&Lin is positioned as an alternative to TrueSkill with minimal loss to accuracy but massively better computational performance. Compute or patents isn't much a consideration for us so eh...
- None of these have anything for "Winning Trend" modifier that Overwatch has, for that I'll need a custom mod. See [this section](#wr-mod).

Going with TrueSkill mainly for its higher renown, can always rerun things with Weng&Lin since its parametrization is [extremely similar](=wenglin-beta). So what parameters does TrueSkill have?

- _mu0/sigma0_ - our initial guess MMR and MMR uncertainty for any brand new player, we set it to 0 and 1 for convenience. _mu0_ is irrelevant for symmetric team sizes ([and overall irrelevant for our sim](=mu0-relevance)). _sigma0_ only relevant in terms of ratio to other parameters which we will scale accordingly.
- _beta_ (β) - global single match [performance](#perf-vs-skill) deviation of a player. The core of classic Elo. What chance does Gold player has against Platinum. Or against GM. Bigger β = bigger chance. Bigger β = games with more noise (Poker). Smaller β = more skill driven games (Chess).
- _tau_ - adds some noise back to players MMR uncertainty after each match. This is what prevents uncertainty from zeroing out, fixing you in place. Bigger _tau_ - more dynamic system, more you move after even 1000th match. We need to estimate typical gains observed in Overwatch then tune this value to accommodate.
- _draw probability_ - important parameter when draws are important. In Overwatch? Don't think so.

Note on scale: TrueSkill by default operates on 0-50 MMR scale (you may know this from Halo) with initial guess being Normal(mu=25, std=~8.33). For convenience I will operate on Standard Normal scale Normal(mu=0, std=1). This is a free conversion as long as everything else is scaled accordingly.

#dropdown

# Choice: Core simulation model #dropdown-sim-model
All these ranking systems have an implied model, which is usually one of these two:

- _Thurstonian model_ where [Performance](#perf-vs-skill) of an individual player is imagined to be a Normal Distribution centered at Skill. Singular match performance is a value sampled from that. Winner is the one with the bigger number. For later systems - team is a sum of players (basically a one fat player).
- _Zermelo / Bradley-Terry model_ which models the probability more directly as `Prob(A beats B) = A / (A + B)`. It is typically stated in this "probability upfront" form so the generative narrative feels somewhat "contrived" (to me at least, [big section why](#zermelo-bt)). Same handling of teams.

I'll be using Normals. Minor effective difference either way I'm quite sure. When it comes to probabilities calculation we'll be mapping differences to one of [those two curves](==<img src='!normal-vs-logistic.jpg' width=380>) which are near identical in the ranges we make the matches in. For more "realism" we could vary the std.dev. of individual Performance distributions but over several matches and even within a single match of 10-12 players it'll just "averagize" into near same amount of noise so I don't think is worth doing.

For the sim step 2 tho, would be interesting to try setting subjects Performance to always equal Skill. A hyper-consistent player so to speak. You could argue a dedicated player might more often be at their A-game. How noticeable will the effect be given there is still noise of every other player? See [variants](#sim-variants) section for this.
#dropdown

# Choice: Learning curve #dropdown-learning-curve

<img src='!main-curve.svg' width=240>

Learning curve that our subjects will follow. Initially I was going to just use plain linear growth. No personal biases, unassuming. Clearly understood to be a "sim". Showcases the band and proximity. Will get the job done. Considered a [sigmoid](==<img src='!sigmoid.jpg' width=200>Slow start, slow end, ~linear in the middle.) but eh, it's still mostly linear yet I lose on conveying simplicity. At a later point, drew something more dynamic (image above) in Inkscape (vector graphics editor) and interpolated over that as an experiment. Realized that it is actually _fun_ to look at and shows more interesting relationship. There's some story to it, how does the estimate repond to different movements. Not entirely unrealistic either if you ask me.

And what is the "truest" curve then? Doubt there's a good or useful answer. Going to depend on persons learning style, what characters they learning, which skills prioritizing, attitude and whatever else. The slow down at the very end is maybe the only significant commonality.
#dropdown

# Choice: Population size and shape #dropdown-population-size

**Size**

Now how is this in the choices section and not in estimates? Eh, after increasing the size enough so that the subject no longer plays with the same "people" every other match it stops making a lick a difference. Here are sim variants of [1k](==<img src='!variants/1k.png'>) and [15k](==<img src='!variants/15k.png'>). Going with 30k as a nice large enough number, more important part would be getting population attributes right (activity section below).

In the real world the total population would be much higher, however it is split between N regions, then there are regional servers within each main region. So the effective pool for any specific player is smaller than his main region population. There might be some interesting [global population interactions](=global-pop-effect) but their effect on an individual will _unlikely_ be detectable. Implementing this is out of scope.

**Shape**

For the shape I'm going with a Normal. Just as the default least assuming choice. It [holds fine for QP]{==<img src='resources/ow-s17-ranks-on-mmr-scale/qp-and-std.png'> [Source blogpost](https://news.blizzard.com/en-us/article/23896785/overwatch-2-developer-blog-matchmaker-and-competitive-deep-dive-part-1) from Dec 2022. White is perfect Normal.}, Competitive may or may not have some similar / mirrored skew but ultimately this will not be a noticeable factor as we are not going into the distribution fringes.

#dropdown

# Estimate: Players activity and population attributes #dropdown-activity

Two things I needed to have realistic activity patterns for. First, what is a sufficiently realistic timespan to improve from low skill to high skill in Overwatch and in that span what is an expected number of matches? That's how much our subjects must play. Second, more important, we don't know the expected error between Skill and MMR in Overwatch population, we also don't know MMR uncertainty distribution of that that population. These two population attributes are partly governed by how much players play, and with an adequate activity model we can at least have a more natural emergence.

**Collect some data**

For this part I have to put my own tender flesh through the brutal process of playing Overwatch Competitive. Process: play a match, snoop through any public profiles after it ends, screenshot the amount of ranked matches a person played each season ([like so](==<img src='!screen-matches.jpg'>)), repeat. Once I have enough or am tired, run an image-to-text software to get the numbers. In the end I have [this](==<img src='!activity-real.jpg'>), a line per player, matches per season. Sort by mean get [this](==<img src='!activity-sorted.jpg'>), I also [collapse long strings of inactivity](=inactivity-string) and get [this](==<img src='!activity-skim.jpg'>).

**Activity model**{#activity-model}

Now I come up with a generative process that produces similar looking data as last image (just no leading emptyness).\
Result looks [like this](==<img src='!activity-synth.jpg'>) and works as follows:

- For each player.
- Draw a value from a [NegBin](=negbin) (fit to individual means). That's mean for this player.
- Predict spread given mean ([linear fit of individual std.dev. to their means](==<img src='!activity-stdfit.jpg'> Very crude stuff, yes.)). That's spread for this player.
- Set individual player NegBin [with those parameters](==Not exactly those, just equivalent. Technical term is moment matching.). Drawing from this distribution gives us the number of matches the player shall play within a season.
- In addition we model player inactivity state as 2 probabilities, one for entering and one for exiting inactivity (fit to data). Technical term is hidden Markov chain.
- Before every season we transition player either into or out of inactivity. If player is inactive, generate 0, if active draw from individual NegBin.

**Biases**

What biases are in this data and therefore my model?

- I'm more likely to encounter more active players than less active ones.
- Ranks in my data are roughly between P5 and D1. Not far from "average player" which is good (for the data...) but only representative of that. There is likely _some_ positive correlation between Rank and Competitive playtime which I am not capturing.
- Public profiles. Hard to reason as to what biases this introduce, maybe just reinforcement of the two above. Person turned their profile visibility on means maybe they are higher ranked (proud), or play more.

Will I account for these biases in the model? No.

#dropdown

# Estimate: Draws (ties) #dropdown
Ties in Overwatch are very rare and the ranking system seemingly discards them completely (nobody moves). We do still have the parameter to specify tho. I look at the [Overwatch 1 2020](#dataset-ow1) matches:

- Competitive: 1,147 out of 42,692 matches = 2.68% rate.
- QP: 19 out of 19,175 matches = [0.099% rate](==Was it even possible to draw in OW1 QP 🤨?).

2.68% it is then, good enough for me. We will not simulate ties just to discard them either way. That said, does this number still affect calculations even outside of ties? It does but to a very minor degree within these rates.

_Aside: why are ties a consideration at all?_

So in a game like Chess where ties can have a very high rate - ignoring them is leaving a lot of information on the table. And even in Overwatch. Bronze forced a tie with a GM? That tells you much. But in a tight SBMM, average "Gold 5 50%" team tying "Gold 5 60%" team at some 2% rate? Points loss will _feel_ insulting and gain will _feel_ arbitrary (although still welcome, I'm sure xD). Most likely worth the information sacrifice.
#dropdown

# Estimate: Tier MMR edges (or tier sizes) #dropdown-tier-thresholds

This evaluates state prior to the addition of Emerald which I decided not to include for the lack of information. See [this section](#current-tiers).

---------

I will need to know [tier sizes](==<img src='!how-big-is-tier.jpg' width=550>) and where they are roughly located in the population distribution (assumed Normal) for two reasons. First, to avoid misrepresenting them too much visually. And second, to have a more truthful translation of UI percentages to MMR movements which I estimate in the next section.

**Into it**

In the blog post [Weekly Recall: Meet Your Matchmaker](https://overwatch.blizzard.com/en-us/news/24224365/) dating July 18, 2025 (OW2 Season 17) we have this quote:

> While you see your MMR as a labeled skill tier, such as Diamond 3, we view it internally as a data point on a bell curve where the center is 0.0. As you go up or down from that point, the number of players on either side drops dramatically. Let’s say someone is internally rated a 2, which is considered a high-skill player around Masters 5.

Master 5 is bottom of Master. So Master spans from MMR 2 and up. Then where is 0 (center)? In Oct 14, 2024 (OW2 Season 12) it was [said to be in Gold 2](=morgan-tweet). Between Gold and Master we have Platinum and Diamond. Do some [arithmetic](=tier-arithmetic) and we get 1 tier spanning somewhere between 0.77 and 0.91 MMR. Raw MMR number doesn't exactly say much about population spread tho. And there is also a half year disconnect between those 2 quotes.

Fortunately both quotes were accompanied by full at the time distribution barcharts ([OW2 S12](==<img src='!ow-dist-s12.png'>) and [OW2 S17](==<img src='!ow-dist-s17.webp'>)). And that's what we need to look at. Let's assume a Normally distributed population and lay those percentages out over it via [Standard Normal PPF](==Turns percentages into z-scores, which are expressed in standard deviations. 1σ = 1 standard deviation.) function ([from older original post](ow-s17-ranks-on-mmr-scale.html)):

<img src='resources/ow-s17-ranks-on-mmr-scale/ranks-on-mmr.png' width=800>

In OW2 S12, as per stated, zero lands dead on G2 around center and 2σ at M5 bottom. In OW2 S17 - zero seems to be around P5 and 2σ at M5 top. _Kinda sorta_ reinforces our Normality assumption. At least up to 2 MMR. Both seasons seem to have their non-edge tiers in under 1 standard deviation width, with OW2 S17 becoming far more uniform (possibly a deliberate effort). Mean size of a non-edge rank in OW2 S12 is 0.9σ and for OW2 S17 it's 0.95σ.

In case you're confused why MMR numbers and population std.dev. [look so similar](=mmr-similar-std). There is a good chance that their target is (was) meant to be a neat 1 MMR = 1 Std.Dev. = 1 Tier but that's not too relevant for us (typed out a lot on that but decided to omit eventually). I'll go with 0.95σ for non-edge tiers and for convenience slightly shift the edges so that Gold is perfectly below and Platinum perfectly above average.

#dropdown

# Estimate: Magnitude of gains / losses #dropdown

How much a single match moves you on average, as well as the distribution of those movements. Dataset I'll be looking at is just my personal movements. Every time I play a ranked match I take a screenshot of the gain/loss progress screen at the end. So since late last year I have around 500 of those screenshots I can [turn to data](=gains-ocr). I deem this [good enough](=better-standard-gain-est) for the purposes.

<img src='!my-gains.png'>

Vertical axis - percentage lost or gained. Horizontal - matches chronologically.  Faded - ["calibration"](==Apparently called "Variance" now...) modifier present. Shape of the marker denotes what role/queue it's from ([here it is broken down](==<img src='!my-gains-broken.png'>)). Placement matches ignored.

Most noticeable thing is the mean shift upwards early on. This is a change from [2025 to 2026](==<img src='!my-gains-broken-ts.png'>Same graph but with datetime on vertical axis.). Could be due to tier size changes, could be due to changes to model learning rate, or a combination. Who knows.

- Here is a version colored for _expectation_ modifiers ("expected", "consolation", etc.): [image](==<img src='!my-gains-expect.png'>).
- And another for _wintrend_ modifiers: [image](==<img src='!my-gains-wr.png'>).
- NOTE: Some small fraction of matches in my dataset have no modifiers information (cases where I'd forget to take screenshot post match and instead screenshot from ranked info menu).

**Mean**

What do I go for tho? Our mean in 2025 is 22 and 26 in 2026 (matches with wintrends and "calibration" mods ignored). In the past I was under impression that the mean is around 20, and I saw that number being thrown around on the forums. There was definitely some increase as seen in the data, but I only really see data of just 2 tiers I hower in. I'm also an infrequent player. Going to go with a target of 23, it's in my historic range but biased low. If my estimate is off, then I'd rather it's on the lower end and I'm not misrepresenting MMR swings as being too wide.

Now what does number 23 represent as my target. Simply "in a perfect 50:50 match between teams of all [established players](=established-player), how much will one player gain or lose". This is something developer can know in advance just as I can. In Elo this would be picking K-factor. How dynamic you want your ranking system to be as a developer. And K-factor is very simple - in a perfect 50:50 match person gains half of K. Note that it is not part of the ["core simulation"](=k-not-sim) but rather an attribute of the ranking system which observes and learns from the matches.

In TrueSkill this is a bit more involved than just half K-factor. Model _tau_ is main influence here. I will need to find what a calibrated player looks like under different _tau_ and selected β, then see the expected movement of a perfectly fair match is.

**Spread**

How much do the movements swing, that general "band" you see in the graph above. I can't do anything about it directly, else it wouldn't be a simulation exactly. Main influence here is matchmaking, for which see the [implementation](#mm-impl). What I'll do is take a look at the simulation results after the fact, and overlay it on my data for a review.

[Here it is](==<img src='!gains-overlayed.png'>), but well... obviously we picked biased down average movements. So let's shift it to better compare the spread:

<img src='!gains-overlayed-adjust.png'>

Looks similar enough to me. That is, if we imagined that orange dots were just a subsample of the blues. Note that blue dots have been [discretized](==Rounded up to nearest integer same an in-game UI does. For better comparison.). And the [histogram](==<img src='!gains-overlayed-hist.png'>) (2025 data ignored). The higher end of the band is mainly introduced by wintrend-mod bolt-on. Without it the sim distribution is mostly symmetric.

Gains in the sim are slightly peakier than reality and seemingly one notch shifted to the right (possibly rounding artifact). Could be due to matchmaking discrepancies, could be population attributes discrepancies. Will not be investigating further however as this is already quite adequate.

For reference the probabilities encountered by the subjects are 80% within 46:54. In OW2 S17 [it was stated](https://overwatch.blizzard.com/en-us/news/24224365/) "most matches (80%) of Competitive Role Queue have a win rate probability within the 45-55% range". So we are coincidentally close to that number (I didn't tweak matchmaking much after implementation, just counted on the activity model to introduce adequate delta variety).

#dropdown

# Estimate: "Winning Trend" modifier #dropdown-wr-mod

No longer called "Winning Trend", _maybe_ renamed to "Calibration Up/Down".

------
This one closely follows gains / losses estimate as I'm using the same personal dataset but from a different angle. Now first of let's define what this thing even is. None of the related rating systems do anything like that. Glicko may _appear_ to have something similar indirectly by modelling player volatility or "consistency". I **highly doubt** it is that however, which I [elaborate on here](#is-wr-vol).

Only official quote I know of in relation to "Winning Trend" mechanics is from [this blogpost](https://news.blizzard.com/en-us/article/23896785/overwatch-2-developer-blog-matchmaker-and-competitive-deep-dive-part-1) dated December 20, 2022 (S2):

> However, this still meant that it took several games for players to get to where they belonged. To improve this, we added a streak modifier system that tracks a moving average of a player’s win rate. When a player wins more than 50% of their matches, we start to increase their MMR faster. This levels out once we see the player’s MMR value has them joining fair matches, which corresponds to a 50% win-rate.

I am taking it as a direct broad explanation of the mechanic rather than some type of analogy in an attempt to explain something different. Mild bit of technical language in the quote helps with the confidence here.

Worth to mention one important characteristic. The modifier only applies when match outcome and trend directions align. If you lose during a high winrate, the loss magnitude is seemingly unaffected (as if the trend modifier did not exist). This is readily verifiable in the game.

**But how am I meant to even estimate that...**

My initial simplest idea is, take a string of consecutive matches, sweep through them with a window of size N (e.g. 20 matches) and winrate threshold T (e.g. 15% above or below 50% W/R) see how well it matches. Check through all realistic combinations of N and T. See what predicts presence of a modifier best. The results were subpar, which means it's time to overfit.

There is a good chance it's not an utterly simple static window. A rolling average window calculation is often accompanied by a smoothing function, which gives more weight to recent observations. So we introduce a simple linear "slope" parameter.

There is also an adequate chance their window takes win probability into account. That would give it a bit more "statistical significance" if you'll allow me say (on their side that is). Inside the rolling window - unexpected outcomes get higher weight, expected get lower. This I decided [not to do anything with ultimately](==I only have discrete "expected/unexpected/even" info from modfiers as a proxy for probability. If I use magnitude of the gains as a proxy, it is affected by other modifiers including wintrend itself, so quite poor... The amount and quality of data I have is lacking too. Keep it simple.) but worth mentioning.

After a gridsearch I end up with some adequate N, T and slope. I wrote some visualization to better make sense of the fit and mess with, a string of matches is shown as "`--++-++OOO-+---XXX`", where `-/+` for win or loss, `O/X` for win with mod and loss with mod. And the final fit is kinda like this ([short clip](!wintrend-fit.mp4), sliders to final fit, no I did not gridsearch by hand):

<img src='!wintrend-fit.jpg' width=750>

**Magnitude of the boost**

Now when the modifier kicks in, _how much_ shall it boost the MMR movement? What I have is the following:

- 26 matches in the data that have wintrend mod, of them:
- Minimum MMR move = 26.
- Maximum MMR move = 46 (or 39, if we filter out matches that have "calibration").

Values I pick for my modified ranker are:

- Minimum boost = x1.1 multiplier.
- Maximum boost = x2.1 multiplier.
- Target average gain of 23 becomes 25.3 at minimum and 48.3 at maximum.

**Implementation**

Implemented completely on top of original ranker. By however much it moves, I revert and move by same amount * multiplier (if trend applies). I will not be using it for initial population distribution (step 1 of the sim) as my confidence of it at scale in terms of accuracy effect is not too high. Keep in mind that Overwatch also never had it for initial "total zero knowledge" population distribution of Competitive.

**Implications on accuracy**

I'm not looking to spend too much time fully evaluating this mod effects. I ran it over Halo and Overwatch datasets to ensure it doesn't break things which it don't (it does have small negative effect on predictive power). My understanding is that at the cost of potentially worse accuracy it may improve system responsiveness in the long run in the same manner larger learning step does. Static dataset won't exactly show that. A good test would be to simulate a smurfing problem and a steady influx of new players, run that for a while then calculate fraction of matches with smurfs or grossly miscalibrated players. For this project it's out of scope.
#dropdown

# Estimate / choice: Model β or the noise #dropdown-model-b

Model β denotes [performance](#perf-vs-skill) deviation of a player. Global parameter, same for every player. In the real world you can roll with the default value for the ranking system, and as your players play they will spread out into some natural distribution. That distribution will have a spread, a standard deviation. This spread is proportional to the β you picked, but you wont know the ratio in advance. This ratio between spread and β is the main characteristic of a game, or rather of the noise in it.

For the simulation we ourselves define the population distribution and its spread. Individual choice of β or spread doesn't matter. Their ratio does. Se we fix spread to 1 and then try to find appropriate β.

I have little to no clue how to do it properly, but I have _some_ data and an idea. The data is a [Overwatch 1 2020](#dataset-ow1). The idea is: run the ranker with a range of possible β's, see which β gives best result (best predictive power). Sounds like a typical "gridsearch". Gotta work... right?

Before moving onto the estimate you might want to see what this parameter means more intuitively and what is the "default". Check [this section](#intuitive-beta).

**The Estimate?**

So the gridsearch. I ran the thing, look where accuracy is best, look where logloss is minimized. Something [like that](==<img src='!grid-ow.jpg'> Don't worry about specific meanings, just showing what it looks like.). I got my answer: [β=2](=b2). Cool, looks maybe possible I guess, as far as my intuition for team odds go (don't say anytn). Let's check [Halo 2 data](#halo-data) too: [β=~1.3](=b13). Hmm alright, interesting. Kinda big for both games maybe? Hmmm. Well, but how about this, if do a simulation of a known, my own specified β, save the matches and then see what I get on it from gridsearch. Surely it'll recover my own truth, yes?

Not. Not at all. Turns out it's all utter rubbish. It works when the matches are completely random, fully random matchmaking. Yeah it gives you the right β, recovers it beautifully, but throw SBMM in the mix? WHACK! Even as little as just lobby balancing on top of random player selection, already messes it all up. Just optimizes towards a large β then plateaus. I won't theorize too much why it does that but I guess it just rewards hedging under SBMM data. Predict as close as possible to 50% otherwise due to such limited delta variety (everything being near coin flip) the incorrect guesses overwhelm the metric. So this [β=2](=b2) can only really be interpreted as some upper limit "it's definitely under 2".

Can't be done. At this point I'm throwing my hands in the air, asked Claude AI for ideas. A blow to the ego but what can you do. Sadly or luckily however, the stuffs it then suggested were far too complicated and over my head (elaborate MCMC setups or whatnot) which would require learning and setting up for who knows how long and the chance of success is still highly uncertain (AI itself had low confidence). Single simplest looking thing it gave me I did try and it produced _exact same junk I was producing myself_ xDD (turns out it was almost my own thing but formulated with dense vectorized code). Ohwell, seems it's got nothing obvious or easily interpretable for my limited intellect.

**Choice**

So that's a fail there. If you're a big pants statistician - give it a whirl and let me know the results. For now I'll go with something midway inside reasonable limits. Which would be what?

- It has to be under [β=2](=b2). Even ignoring results above, the personal variance probabilities are whack at 2.
- Halo 2 data plateaus at around [β=~1.3](=b13) (probably because it's a bit more constrained by looser SBMM). Objective based modes in Halo should in principle have very similar noise to Overwatch.
- At the lowest limit we have β=0 which means everyone always performs exactly at Skill.
- Arbitrarily small β may look like [β=0.2](=b02).
- Chess has default system scale of [roughly 200](==I realize it's quite murky given Logistic curves. Eyeballing here mostly.) and empirical population typically distributes to a spread of 320-450. Which gives us range of roughly [β=0.4](=b04) and [β=0.6](=b06) (200 divided by population spread).
    - You can go to [lichess stats](https://lichess.org/stat/rating/distribution/classical) to verify that range. They don't list Std.Dev. but you can calculate it from shown frequencies which is what I did for Classical/Rapid/Blitz/Bullet.
- TrueSkill default is [β=0.5](=b05). I'm unsure how this exact value was chosen however (original paper does not say).
- Secondary source at [trueskill.info](https://trueskill.info/help.html) mentions there was subsequent work done and the fit for skill based Xbox Live games are as such (standardized values): Golf [β=0.4](=b04), Car racing [β=0.6](=b06). For games of luck: UNO [β=2.5](=b25).

Going with the default of [β=0.5](=b05), which appears to be in range for skill based games. I will still include [β=0.2](=b02) and [β=1](=b1) display in the [variants section](#sim-variants).

#dropdown

# Implementation: Matchmaking #dropdown-mm-impl

- Begin "season".
- For each player: from individual [activity model](#activity-model) ask how many matches this player "wants" to play this season.
- Set the amount of total "periods" to happen this season. Find the player with highest number of desired matches. That's the number of total periods.
- For each player: assign periods in which this player is "active", distribute it in random Uniform fashion across total periods. Number of active periods for a player will equal to their number of desired matches.
- From 1 to total periods.
    - Select all players that are active in this period. This is our active pool.
    - Select a random player from pool. This is our seed.
    - Select players from pool whose MMR is within seed MMR ± [distance](==Roughly 1-2 divisions.).
        - Keep widening the distance if not enough players.
        - This is our narrow pool.
        - Create N random matchups from narrow pool.
            - [Lobby balance](=lobby-balance) each matchup.
            - Pick the best one in terms of [quality](=quality).
        - Simulate a match. Update player ratings on the outcome and remove them from active pool.
    - If active pool is not exhausted, go back to seed selection step.
    - End period. Any leftover players (not enough left for a full match) become forced seeds in next period.
- Season end.

#dropdown

# Implementation: Lesser details #dropdown

- The day/month display in the initial animation is just match number divided by 5. From my own experience and after looking at the [activity data](#activity), I decided to pick 300 as the number of games a "dedicated" player will play in a single season. Overwatch season usually lasts 2 months, so that's 300 matches divided by 60 days equals 5 days average. This is also roughly an hour+ every day or a couple hours every other day.
- I'm doing 6v6 matchups, not 5v5 like the current state of role queue. Initially went with 6v6 because [related dataset is 6v6](#dataset-ow1) but that dataset did not prove too useful. That said since I'm simulating open queue - 6v6 is more in line with the current state of things (open queue in S5 is also 6v6). Plus minus 2 player doesn't have an overly noticeable effect on the result either way, see [variants](#variants).
- Because this project is focused on calibrated players I've not done much to tweak or validate that initial calibration behaviour (speed) closely matches reality.
- Difference between MMR and simulation ground truth will be biased depending on how far and wide the population has spread out ([even when run to equilibrium](=elo-bias)). This is even more so the case with SBMM. Hence I need to account for it to avoid creating a misleading display. I do it by asking "what is expected place in the population given ground truth X" for an unbiased value appropriate for any population state.
- Under our activity model it's possible for subjects to encounter completely fresh players. This isn't true in Overwatch because Competitive MMR is [_in some form_ pre-set from QP MMR](=="Seeded" is the term developers use. Could be something like a MMR multiplied by a fraction and thresholded. Plus some large but not "fresh player large" uncertainty value.) and you have to play a number of QP games before unlocking Competitive mode. Hence during the first step of the simulation I'll enforce everyone to have played a minimum of 40 matches (after initial from-zero warmup season).
# dropdown

# Simulation variants {#sim-variants}

- [Winrate mod disabled]{==<img src='!variants/nowr-100.png'>`(100 subjects)`}.
- [Linear learning curve]{==<img src='!variants/lin.png'>`(100 subjects)`}.
- [Hyper consistent player]{=var-consist}. Subjects always perform at exactly Skill.
- [5v5]{==<img src='!variants/5v5-100.png'>`(100 subjects)`}. Was surprised that it's not more prominent, ran a [1v1]{==<img src='!variants/1v1.png'>`(50 subjects)`} afterwards as a sanity check.
- [1k population]{==<img src='!variants/1k.png'>`(50 subjects)`}. [15k population]{==<img src='!variants/15k.png'>`(50 subjects)`}.
- More or less noise in the game. I do believe the main variant is in adequate ballpark, but here are two extremes:
    - Very little noise: [β=0.2](=b02) ([graph]{==<img src='!variants/b02.png'>`(50 subjects)`}). Lots of noise: [β=1](=b1) ([graph]{==<img src='!variants/b1.png'>`(50 subjects)`}).
- Different climb duration.
    - [6 months]{==<img src='!variants/6mon.png'>`(50 subjects)`}, [16 months]{==<img src='!variants/16mon.png'>`(50 subjects)`}.
    - Both have extra 1 season (2 month) of zero growth on top.
    - Reference 10 months is squished on horizontal axis to align.
- [Instant progress]{=var-instant}.
- Soft reset strategy [applied to a linear progression](=var-reset).
- Matchmaking variants:
    - [Tighter MM]{==<img src='!variants/mm-xsbmm.png'>`(50 subjects)`}, [Random MM]{==<img src='!variants/mm-nomm.png'>`(50 subjects)`}, [Random MM + lobby balancing]{==<img src='!variants/mm-lbmm.png'>`(50 subjects)`}.
    - Winrate mod is disabled for random MM, it _really_ breaks under it (as winrate becomes much less indicative of error).
    - Random MM (extreme) probability calculations are much more "contrived", meaning those runs have far less credibility. [See here](#odds-at-the-extremes).

# Miscellaneous

# Performance vs Skill #dropdown-perf-vs-skill
You win a match against your friend. You _performed_ better than him _in that match_. You played 9 more games and lost 2 out of those. 3 total losses and 7 wins. Your _average Performance_ is 7/10 (7 won out of 10 total). That's Skill. And singular performance in any given match can be seen as 1/1 (win) or 0/1 (loss, 0 won out of 1 total).

Similarly, in some matches you will play like Gold 1, in others like a Platinum 3 but on _average_ it may be Platinum 5. That's Skill. Skill = average Performance. Performance = Skill ± noise. We can then define Performance as a Normal distribution centered at Skill. Distribution of all possible performances you might show in any given match. Centered (most likely to be) at Skill.

That "personal" Normal distribution of potential Performances is core of original Elo formulation and some derivative systems including TrueSkill. Not to be confused with the [other Normals](=other-normals).

Now what is the size (standard deviation) of that distribution? In isolation that is irrelevant for the ranking algorithm, whatever number you pick will work (as long as you re-scale the K-factor proportionally). Larger number - the wider your population spread will be, yet ordering of player ranks will remain same, and so will the probability calculations.

Unfortunately if you are moving from some other, maybe more crude ranking system and want to somewhat preserve the meaning and scale of old ranks, that's when you have to pick Performance deviation more carefully. That is where the classic Elo 200 points comes from, Arpad Elo [picked it to keep parity with pre-Elo conventions](=arpad-parity). For the purposes of the simulation I also need to more carefully select something adequately representative of _noise_ inherent to the game in the real world.
#dropdown

# Model omissions or oversights #dropdown-model-omissions

Here I'll list some factors not present in the model that could meaningfully affect the progression in the real world. Accompanied speculations are also just that - speculations.

- Rank "soft" resets. Most severe shake-ups. Attempt at replicating it and [applying to a linear progression](=var-reset).
- Any other large population shake-ups such as big shiny additions drawing new / dormant players in, or "drive" events.
- Role queue. Main effect of role queue would be the expected impact of a role relative to others. Say if damage role is 1.1x more impactful than support role, this may tighten the expected band and reduce error when playing damage. Maybe.
- Potential correlation between [skill and consistency](=consist-corr). Higher consistency regions could have tighter bands.
<!--  -->
- Groups (or pre-mades). None of that is modelled. This would in theory hamper progression given the opposite team has a higher chance of containing groups than your team. Would need to be quite prominent however to noticably manifest over noise on average. Prominent both in frequency of group ups and how much effect grouping up has on joint Skill.
- Cheaters. Very similar deal as groups. "Cheater compensation" (Overwatch specific) may however offsets the effect to some extent.
- Leavers. Inverse effect. This should on average boost the climb as your team has lower chance of a leaver (unless subject themself is prone to leaving). And "leaver compensation" modifier (Overwatch specific) magnifies the effect.
- Any "incentive" modifiers such as "New/Reworked Map" (Overwatch specific).

Cheaters, leavers and any of those "funny" modifiers I highly doubt can noticably manifest over the noise. Slightly less skeptical of groups however.
#dropdown

# Probabilities of extremes #dropdown-odds-at-the-extremes
Now, under 0.1% chance of G5 team vs P5 team don't sound right me, you'd think it's something in the range of 10% at least. Yet let's consider the following:

- We never get to see such clear cut differences in the game. Even if the match range is large, the average difference will still be minimized by SBMM via [compensating and lobby balancing](=sbmm-compensate).
- Ranks we do get to see in the real world are still estimates, which can have fairly high expected drift/error, every "Platinum" you see is an occasional Gold or Diamond.
- Much of the intuition is built through 1v1 duels. G1 player may have 30% chance against P1. But what chance do 2 G1 players have against both beating 2 P1 players? Independently but jointly it's 30%*30%=9%! In real match it's not independant duels however so the odds have to be fit specifically for the matchup, yet the general trend will hold, more players = more impact of the same difference in average. And the intuition falls apart.

It's still an odd thing to consider, tiny numbers are hard to reason about intuitively. Investigating it further is out of scope and irrelevant given we are doing SBMM. Data on clear cut lopsided matches is far too limited in the real world, too big of a side quest to pursue for now in any case.
#dropdown

# Current state of Rank tiers #dropdown-current-tiers

First, why not include Emerald? I started this before Emerald was added and after contemplating including it - concluded that there [isn't enough data](==Do not bring up "Hero SR".) to get a definite idea of the current state of things. From [11 Aug 2026 patch](https://overwatch.blizzard.com/en-us/news/patch-notes/live/2026/08/#patch-2026-08-11) we know the following:

- "A new Rank has been added between Platinum and Diamond called Emerald. ..."
- "This Rank Redistribution primarily focuses on moving players that were Platinum and Diamond into Emerald, but the highest Divisions of Champion will now also be more exclusive."

**Public percentiles**

In S4 it was also made so you can see what percentile of population you sit at in terms of Rank (only at match end, alongside Rank movement). There was some community effort to figure the distribution from it ([post](https://old.reddit.com/r/Competitiveoverwatch/comments/1volpog/where_can_i_find_the_ranked_bell_curve/p3qnz8o/), [data spreadsheet](https://docs.google.com/spreadsheets/d/12LnDlSlx5colz3EuHnd3en0XGKLiErsLLTGX9Ogq0ks/edit)). I've taken a closer look at this data and plotted it like so to get an idea:

<img src='!user-dist-pct.png'>

`Ignore the GM/Champion being squeezed, it's rounded to just 99% or 100% so you get no precision at the top. Points are scattered over vertical axis just for visibility (every next point in the dataset is placed a bit higher than the previous, chronological).`

Now, with an assumption of Normality we can turn x-axis values (%-es) to z-scores (standard deviations) and plot that which is what I'm more interested in: [image](==<img src='!user-dist-z.png'>). And it is not quite what I expected. For all I know the average tier size now could be as small as half an std.dev. which is, well, near half of what prior released distributions indicated. This new size should have somewhat reflected on average gains/losses too yet I've not noticed that (unless [learning rate](=learning-rate) related parameters were also altered but that's a much more significant change compared to arbitrary tier demarcations).

Before coming to any conclusions I'd rather wait for a complete summary chart like what they've released in OW2 S17. Hopefully the addition of personal percentages won't become an excuse to never post those again.
#dropdown

# Calibration? Variance? Calibration Up? Down? What? #dropdown-dumbrename

This is just a rant into void. Skip if this type of thing isn't for you.

In Season 4, in addition to new Emerald tier, the following change has taken place:

- "Calibration" / "Winning Trend" / "Losing Trend" modifiers - gone.\
- "Variance" / "Calibration Up" / "Calibration Down" modifiers - replaced them.\
- [Screen before](==<img src='!owmodsgood.webp'>), [screen after](==<img src='!owmodsugly.jpg'>).

Now you may ask, are these exact same modifiers? I wouldn't know, there was nothing said about this change in the official channels. Fairly confident they are indeed, the exact same modifiers. Seem to work the same. For now let's roll with this assumption.

**Winning Trend**

The "Winning Trend" modifiers was actually first known as ["Win Streak"](==<img src='!owmodsbad.png'>) back in OW2 ~S9. That still tells you what it is clearly but the word "Streak" is confusing, a single loss breaks a streak, but it does not break a trend (which it didn't), hence the later rename to "Winning Trend". Beautiful rename! Brilliant! Precise wording, tells you what it is. But now... I don't think we should rest on our laurels, let's rename it again except use the most vague language possible and RE-USE a word from a different modifier which has its own meaning already! YES!

Now what possible reason is there for such a rename? My guess is babying. You are on a loss streak and ranking system further blastin ya with "you losin eh? here, lose even MORE coz u losin a lot hahaha!" which is maybe infuriating and feels arbitrary? Perhaps. So we solve it by renaming the modifier to something more mysterious sounding, something that maybe makes people think there's more goin on behind the scene, something "smarter" than it is hence less arbitrary.

Now can it actually be, in fact, something smarter? Maybe. Doubt it. But not impossible. Doesn't help the naming tho. You could argue that conceptually it's kinda sorta doing similar thing as "calibration" or that it is "losing confidence" that way, but is mashing and blurring concepts into one pile a good call? I don't think so.

**Calibration**

This one is actually fairly mysterious for a player unfamiliar with modern ranking systems and [uncertainty](=uncertainty) (or just Bayesian statistics). However it's not present for long per each player and the word "calibration" is quite fitting in my opinion. Wide initial comparisons through larger cohorts to get an adequate measure fast. Now they seemingly decided to call it "Variance" instead. Why? Probably to avoid confusion with renamed trend modifiers. What does the word "variance" mean? Mostly a statistical term for spread. You could [relate it to uncertainty](==High uncertainty IS a high variance of the MMR estimate.) if you already know what that is I guess. And if you don't? Then it just reads like a description of the effect itself "you are being swung wide" - "yeah okay I can see that".

**Conclusion**

Unnecessary shake up to a pretty decent well iterated upon convention. Not to come off as overly critical, I _highly_ appreciate current Competitive UI and the "modifiers" introduced in S9, risky move and a respectful one towards the player. These namings just seems an odd quirk slipping through, like when they had ["Volatile" modifier](=ow-vol).

#dropdown

# Is "Winning Trend" just Glicko 2 Volatility? #dropdown-is-wr-vol

Highly unlikely. First, let's see what it is. Glicko rating system has 2 parameters per player: Rating and RD (uncertainty). Glicko 2 adds a 3rd parameter: Volatility. What does it model? Volatility (xD). Consistency is maybe a good word to use. Perform according to ranker expectation? Volatility shrinks. Surprise outcome? Grows. Volatility is a small value that is added to RD at time of rating, larger RD => larger Rank movement. If you win lots of matches in a row in SBMM, chances are - you are defying expectations. And that'll grow Volatility, and that can look like a "streak" bonus (or Overwatch "Winning Trend"). But it isn't.

1. Developer quote I included in [related section](#wr-mod) strongly indicates that it's a direct view onto winrate, not some "influence several degrees away".
2. "Winning Trend" is selective, it only takes effect when match outcome aligns with trend direction (lose once during a large win streak - loss result is not affected by trend). In case of Volatility, once it puffs up the RD, you'll keep gaining _and_ losing increased amounts regardless of how you got there.
3. Volatility doesn't need strong winrate to grow, it's just _more likely_ to grow in it. This means you could see cases of "Winning Trend" showing up when there is zero or barely any trend. It's less likely to happen, but in a game as large as Overwatch you'd see some reports of confusion.
4. Glicko 2 is designed to rate consecutive groups of matches at once ("periods"). Overwatch has no such thing. One _could_ just rate after every match anyway ("period of 1") and I won't speculate how much it would worsen the algorithm but I'm confident it's not insignificant. Which feeds into the next point.
5. Volatility is somewhat abusable. Throw a number of games to puff up your RD, then go tryhard and carry yourself back up hopefully landing higher before RD shrinks. This could be exaggerated by "periods of 1 match" design.

There may still be ways to shoehorn it in (with a second copy of RD or whatever else) but in general I really don't see Overwatch maintaining a mechanic like this.

#dropdown

# Technicals

# Intuitive view on β or Performance noise #dropdown-intuitive-beta

So... if we know how large a single Overwatch rank tier is ([in terms of population spread](==<img src='!how-big-is-tier.jpg' width=550>)), we can say a thing like "under β=0.7 the chance of Gold team defeating Platinum team is XX%". Based on dev comments and released distribution numbers I will assume size of 0.95 population std.dev. for a single tier ([full rationale](#tier-thresholds)).

The default TrueSkill β is β=0.5. We can come up with the following representation:

--------
<bspan style='width:45px'>35%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>17%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>2.87%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>46%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>39%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>29%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>5%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>0.05%</bspan> chance for G5 team vs P5

β=0.5, 6v6, _known_ Skill (no uncertainty), just Performance noise β

--------
Notation: G1 = "Gold 1 0%", G3.5 = "Gold 3 50%", P for Platinum. I will use this form in the tooltips for β going forward. The second list is essentially team Skill sum difference of: 6 tiers, 3 tiers, 1 tier, 2.5 divisions (half a tier), 1 division. Divided by 6 you get team average differences of 1 tier, 3/6 tier, etc. The Gold/Platinum choice for the intuition is arbitrary, in roughly uniform tier sizes (in terms of population std.dev.) it is irrelevant (at least for non-edge tiers).

These odds seem too extreme at the tails, don't say? They do to me. [Here](#odds-at-the-extremes) are some thoughts on that if you care. We mainly need it to be adequate at the close differences however, since both in real Overwatch and in the sim - matches are made via SBMM, which does not (or very rarely) create clear cut [lopsided matches](==Lopsided statistically in terms of MMR, there will of course be horrid matches that look "good on paper" to MM.).

Technical aside 1: These are true odds we are looking at which we would use for the sim. When evaluating the ranker we'd look at "calibrated" odds instead, which operate on MMR and uncertainties rather than Skill. For default β and and teams consisting of [established players](=established-player) it could [look like this](=b05sigma).

Technical aside 2: since the noise in the model comes entirely from performances, the performance must additionally encode any external noise in the game (e.g. dice roll). Not too relevant for skill based games but something like map selection could be seen as such.
#dropdown

# Zermelo / Bradley-Terry / Logistic #dropdown-zermelo-bt

This section is very esoteric and goes into a mild bit of technical detail on a later Logistic flavor of Elo (but outside of Elo context really). Not related to the theme of this page but w/e. If you ever tried to wrap your head around Logistic Elo equation and either failed or didn't quite get there - strap in because this won't help either (as I also don't fully get it). At least from generative angle (if there is one).

**Raw odds**

So we have A and B as some "scores". A/(A+B) is the probability A beats B. Alternatively A/B are the odds. That's it, that's the model. Those scores only make sense as ratios of one to another. You then try to come up with an optimization / fitting technique where you evaluate some data and set the scores in such a way where A/(A+B) gives probability closest to reality between a bunch of A's and B's (such as a bunch of players). If it's just two players and they played 100 matches and A won 40 of them then A=40 and B=60, P(A beats B)=40/(40+60), simplest case.

**Log odds**

Annoying part is, 1/2 is the same thing as 10/20 and A also has to be positive (relevant for optimization algorithms). If we instead use A=e<sup>a</sup> and B=e<sup>b</sup> (so P(A beats B)=e<sup>a</sup>/(e<sup>a</sup>+e<sup>b</sup>)) and operate on small a&b scale those problems go away and with some algebra that formula turns into Logistic Regression which everyone really likes in statistics and machine learning (it's the "fit a line through points but squish it to get probabilities"). Coming up with fitting and optimization techniques in this form is meant to be simpler. Difference between points in this scale now matters and has _some_ meaning. 2 is bigger than 1, but 20 is much bigger than 10, "a" minus "b" = logodds that A beats B, exponentiate that you get odds (it's better than no meaning...). And what do a&b represent by themselves? ¯\\\_(ツ)\_/¯

Did the "lets do e<sup>a</sup>" part above seem to come out of nowhere? It looks as such. Zermelo in his [1929 work](=="The Evaluation of Tournament Results as a Maximization Problem in Probability Theory", translation available in pages 167-186 of "Annotated Readings in the History of Statistics" by H. A. David, A. W. F. Edwards) seem to operate on raw scores, [Bradley-Terry 1952](=="Rank Analysis of Incomplete Block Designs") as well but for Bradley-Terry Wikipedia states "Bradley and Terry themselves defined exponential score functions p=e<sup>b</sup>" and cites indirect source. This scale change seem a slightly later thing.

**Generative part**

There is a similar to Thurstonian story that the model can be dressed in: since we are mapping distances to Logistic, there is a distribution called "Gumbel" (bell shaped but asymmetric). If Performance distributions are drawn from Gumbels _of same std.dev._ then distributions of differences is Logistic. And that framing "fits" the calculation. However most of the original sources do not frame it like that nor are "imagining latent variables described by Gumbel" so eh.

From all that I've read I'm pretty confident that, in the context of Elo-based ranking systems, Logistic is simply used for convenience and computational efficiency. It's simple and approximates a Normal okay (Normal CDF is rough computationally).

**Zermelo? Bredley? Terry?**

Ernst Zermelo was the man who first came up with the A/(A+B) model for "ratings". First known published work (1929) on this model at least. Or maybe not first, but in our context he appears to be first. And this was _exactly_ about Chess ratings. Then in 1952 Bradley and Terry come up with same model independently but for a different thing to do with [experimental design](==Design of experiments and their analysis given design specifics.). Example data they look at is "taste-testing experiment on pork roasts from animals fed on one of three corn rations with peanut supplements" xD.

Zermelo work is less know (yet more relevant in our context) so in most modern literature this model is most often referred to as Bradley-Terry model or shortened to B-T. Elo by Arpad Elo is formulated around 1960 and not in terms of this model but an earlier Thurstonian model for psychometrics, then at some point Logistic [got adopted](==When and how widely you'll have to research yourself as I don't have a definite answer.). In Arpad Elos book "The rating of chessplayers, past and present" he does review [the logistic in some later chapter](==<img src='!arpad-verh.jpg'> First few related paragraphs.), however Zermelo or B-T do not come up anywhere.

Some extra historic context (pre-Elo): [page from a book](==<img src='!stats-book.jpg'>. "Annotated Readings in the History of Statistics". Page 161. Chapter "Comments on Zermelo 1929").

#dropdown

# Dataset: Halo 2 Beta #dropdown-halo-data

This one is mainly for reference and comparisons. Matches spanning summer 2004, public beta test of Halo 2 before it was released in November 2004. I believe it's a fairly well known dataset in ranking system development and testing. Both TrueSkill and Weng&Lin original papers state to be using this dataset for evaluations. Currently [available here](https://github.com/dotnet/mbmlbook/tree/main/src/3.%20Meeting%20Your%20Match/Data). Single match has [this information](=halo2match).

Main interest for us is "Halo2-SmallTeam.objml" selection. We have the following breakdown:

- 15k/25k - Total matches. First number - fully filled 4v4 matches. Second - any matches (including 3v4, 3v3, etc.).
- 8,287/13,495 - Capture The Flag.
- 3,129/5,216 - Assault (bomb related objectives).
- 4,288/6,846 - Slayer (team deathmatch). Will likely be filtering those out.
- 4,960 - Unique player identifiers.

Distribution of matches over the timespan, single dot is singular match (vertical axis is just random jitter to help visualize).

<img src='!halo2-matches-jitter.png'>

Distribution of matches per player (how many matches each person played total):\
`median=11 mean=28.8 q75=37 q95=115 q99=191 max=580 std=41.9` [Histogram](==<img src='!halo2-played-dist.png'>)\
Influx of new players over time [linechart](==<img src='!halo2-newbs.png'>).

High quality, dense dataset. In theory, at least at the start, this dataset may have none or looser SBMM (just due to minimal prior knowledge on players), but there likely IS some SBMM throughout (just not TrueSkill as the dataset predates it).
#dropdown

# Dataset: Overwatch 1 2020 #dropdown-dataset-ow1

A dataset of 61867 matches from OverTrack.gg of various people who used it. This was a 3rd party program that would take regular screenshots of the game as the game runs then turn them into data via image-to-text software. A way to track personal match history basically. I believe it is now defunct. The dataset [spans 2020](=ow1span). Single match has [this information](=ow1match). [Download here](=ow1dl).

- 41k - Competitive. 19k - QP (filtered out from all further calculations).
- 218k - Unique player identifiers (Comp).

Distribution of matches per player (how many matches each person played total):\
`mean=2.3 median=1 q75=2 q95=5 q99=17 max=856 std=9.1` [Histogram](==<img src='!ow1-played-dist.png'>)\
Influx of new players over time [linechart](==<img src='!ow1-newbs.png'>).

Stark contrast to Halo 2 dataset. Several issues to cope with (in order of severity):

- _Very_ sparse in terms of per player involvement.
- Heavy SBMM data. Minimal delta variety. This is late Overwatch 1.
- General selection issues. This isn't a contiguous slice of a dense cohort like Halo 2 Beta. It's individual slices from a number of participants (potentially belonging to disjointed cohorts).
- Selection bias 1. What kind of person installs this, could be correlated positively with skill.
- Selection bias 2. Bias towards people with a skill on an upward trajectory (aiming to improve) rather than static.

**Deeper look at connectedness**

Wanted to look at how interconnected players are in this dataset just in case there might be some funny business. First I want to isolate our targets to just "owners": players who originated the data, the ones who installed the program. With a [simple heuristic](=owner-heuristic) I isolate owners to just 1406 players (0.65% of all). First, their activity distribution:\
`q05=10 q25=22 mean=63.7 median=36 q75=67 q95=221 q99=448 max=856 std=85.8` [Histogram](==<img src='!ow1-played-dist-owners.png'>)\

If we build a [social network graph between owners](==Appearing in the same match together means a single connection, how many matches they appear together in is the strength of the connection. Undirected weighted graph.), that graph is fully connected, which means the entire dataset is also fully connected (you can start at any node and reach any other node just by following direct neighbors). Maximum degrees of separation between any two owners is just 4 hops (2 on average), which means for the entire dataset it's 6 hops max (which tracks - [wiki: six degrees of separation](https://en.wikipedia.org/wiki/Six_degrees_of_separation)). Visualizing the network is a bit rough given how interconnected it is, but here's one variant:

<img src='!ow1-network.jpg'>

Couple [other algorithms](==<img src='!ow1-network-alts.jpg'> It may seem other views are more informative but I believe some of these algorithms and their configs can somewhat "force" arbitrary visual clusters for nicer looks which could be bogus.). And if we inspect any specific node it [looks as such](!ow1-network.mp4). There's a couple tightly connected subgroups but otherwise even those still have many relations to the overall network. Color subgroups are selected via [Louvain](https://en.wikipedia.org/wiki/Louvain_method) method for finding communities in a graph.

This mainly provides me with a bit of confidence about dataset quality or rather lack of obvious flaws with its connectedness. There can be more done like ranking and clustering by rank buckets (tiers) or teammate vs enemy connections for an even deeper look but I'll stop here.
# dropdown

# Code #dropdown
Most of the code for this is just a horrid mess of dozen jupyter notebooks and experimental snippets. I include core algo and modules just for reference [here](https://github.com/hermit-crab/pages/tree/master/resources/rank-follow-skill/code). It's very slow due to being written in a language that is not appropriate at all for a simulation.
# dropdown

<div style='height: 300px'></div>
<video id='bgvid' src='' style='opacity:.6;position:absolute;bottom:0;max-width:100%;' autoplay muted loop playsinline></video>
<style>body {position:relative;}</style>
<script>
let seq = parseInt(localStorage['_hogseq'] || Math.random()*3) + 1;
if (seq === 3) seq = 0;
localStorage['_hogseq'] = seq;
document.getElementById('bgvid').src = 'resources/rank-follow-skill/x-' + [
    'hog', 'ball', 'mei'
][seq] + '.mp4';
</script>

<!-- ########################################################################################### -->
==refs
=consist-corr
It's possible, some may even say likely, that higher skill player is often also a more consistent player. It sound like maybe an obvious thing, yet I'm highly skeptical of what consistency is at different levels versus what we perceive and reliably detect as consistency in general. As well as how different mistakes or imperfect plays map to noise in the outcome at those different levels. Doubt any "intuition" is very helpful here.

=var-consist
<img src='!variants/consist-100.png'>`(100 subjects)`

Sadly, it seems even completely eliminating your own noise has little to no noticeable effect.

=var-instant
<img src='!variants/instant-unsmooth.png'>
`(50 subjects, no smoothing on graph)`

<span style='color:#d00'><b>NOTE!</b></span> Overwatch likely has additional mechanisms for detecting and handling extreme cases like this (cases that may correspond to smurfing, boosting, cheating etc.), so big grain of salt with the visual. I also did somewhat lowball maximum possible bonus of the winrate mod, it may go much higher in reality.

=var-reset
<img src='!variants/full-pop.png'>
`(100 subjects, no smoothing on graph)`

- <span style='color:#d00'><b>NOTE!</b></span> Massive grain of salt. This is a very rough guess on how rank resets may function. No estimations on real data were done.
- Entire population plays for 6 seasons (but only subjects are progressing in Skill).
- On season 2, 4, 6 a "reset" strategy is applied.
    - `MMR := ((MMR - mean)/std)*0.85`
    - `Sigma := min(0.7, Sigma + 0.3) if Sigma < 0.7 else Sigma`
    - Where "`mean`" is population mean MMR, "`std`" is active population MMR std.dev., "`Sigma`" is uncertainty. Active population are players with 50+ matches.
    - For MMR this is something like standardization with an extra squeeze. And uncertainty is just bumped a bit unless it's already large.
- Because the population now expands and collapses over time, the "expected MMR under Skill" is more moot. I've measured population state at start and at end then extrapolated inbetween for something adequate. Don't give too much credence to error here in any case.
- Interactions between winrate mod and enlarged uncertainties may also be unrealistic.
- Note that in Overwatch these resets are also sometimes accompanied by changes to tier edges (e.g. "we want more people in GM"), which makes everything even more moot.

Was surprised to see minimal to no band expansion following resets, maybe this is "too soft" on uncertainty. Or maybe my expectations are wrong.

=elo-bias
Equilibrium meaning roughly "long time" or "distribution no longer warps meaningfully as time goes". There's a [dense mathy paper](https://proceedings.neurips.cc/paper_files/paper/2024/file/f9db8bd38c36391ddc4ccc0d23effdbe-Paper-Conference.pdf) going into underlying mechanisms of this, but it can also be verified with a simulation. The full breadth of this and related issues is too broad for this page to go into (even tho I initially wanted to). Maybe another time.

=gaussian
Through the page I'll use the title case "Normal" to refer to Normal or Gaussian distribution. Something like people heights is said to be normally distributed. A good way to understand it better is to perhaps contrast it with something like wealth distribution (Exponential-ish). You're better off googling this.

One pertinent trick that statisticians do is they model their guess or "belief" about something as a Normal. Instead of outright saying "I think this guy is Diamond 2", you'd say "I think he is Diamond 2 ± 3 divisions" and the size of your uncertainty ("± 3 divisions") you then imagine as a Normal centered at Diamond 2.

=ow-vol
Historical note: "Demotion" was called "Volatile" at first ([screenshot](!owmodsbad.png)). And that one was just to an unprecedented degree atrocious vague naming choice (AND the description of it also used the word "calibration"!). I pure struggle for words here. In case you don't know this was simply demotion protection stuff, nothing to do with the underlying system, more so "cosmetics" (which I personally appreciate, it is confusing at first, but once you know what it is I think it has its place, with the right wording around it).

=uncertainty
Simply put if you're a new player, the ranking system has high uncertainty about you, it'll move you a lot as it thinks there's a decent chance you might be much higher or much lower (as it doesn't know better just yet). As you play more matches, uncertainty shrinks, you no longer swing. Some systems like Glicko recommend to also increase uncertainty over time when person does not play. It seems to be true in Overwatch as well, do not play one entire season and you'll become unrated and will see "calibration" for some early matches. Rank soft resets seemingly do the same thing (in addition to also moving the actual point estimate MMR).

=ow1span
<img src='!ow1-matches-jitter.png'>
Distribution of matches over the timespan, single dot is singular match (vertical axis is just random jitter to help visualize)

=ow1dl
[https://zenodo.org/records/10359600](https://zenodo.org/records/10359600)\
(error in the description on that page "team of 5 vs. 5, with no possibility for ties", this is 6v6 data and there _are_ ties in the dataset)

=owner-heuristic
- Calculate how many matches each player played total. Store in a table.
- In each match, select player in the match who has most total overall activity. That's this match "owner".
- Select unique owners.

Not perfect but good enough for the purposes.

=ow1match
<pre>
team A: 618041a39dbf 71b1535c131d 823fc9207d02 7c608fe82805 627e18c669c4 2fcaa734d90a
team B: 516a260c3905 dc314506736d 18d4201130f0 4d6844ed4259 76809127ced2 99ba2206d940
outcome: B won
mode: Competitive
timestamp: 1578111472
duration: 1009
</pre>

=halo2match
<pre>
team A: Gamer00172 Gamer00204 Gamer00233 Gamer00083
team B: Gamer00065 Gamer00231 Gamer00232 Gamer00180
outcome: B won
mode: CaptureTheFlag
id: 215918
timestamp: 1089753726
</pre>

=quality
Slightly more complicated than just find closest to 50:50. A match consisting of all brand new players is a perfect 50:50 (high total uncertainty / little prior information). I made a crude quality metric that punishes lack of information and lopsided odds roughly equally.

- TrueSkill suggested quality metric is maximizing chance of a tie. This also punishes lack of information when applied to otherwise fair matches (it's a bit heavy to calculate and my sim is already quite slow).
- In the real world you have several more considerations such as groups and in the case of Overwatch - role delta (minimizing MMR differences within roles in role queue).

=lobby-balance
Schoolyard balancing: put best player on team A, second best on team B, third best on team A, etc. Slightly more complicated however to unbias it. Snake draft algorithm, the order goes "A B B A ; A B B A..." but same concept.

=k-not-sim
In the actual simulation of the match and its outcome, K-factor is not involved (or any learning rate or MMR uncertainty related parameters, e.g. _tau_).

=established-player
Players that played enough matches to be somewhat "figured out" by the ranking system. Typically means uncertainty value has shrunk enough. But more generally and from a players perspective it means average gains and losses no longer getting smaller or swinging (in magnitude).

=gains-ocr
An aside and advice: I used Tesseract (old school OCR / image-to-text software) for this. It's fast I thought, good enough. Big mistake. Doing OCR on non-standard fonts with various thickness, outlines, shadows etc. is a gigantic pain and you'll be cleaning up after it for ages. Use some local Multimodal LLM (e.g. Gemma, I switched to that for player activity data) or something that just isn't Tesseract. Heavier/slower to run but saves time and a headache forward.

=better-standard-gain-est
Better way to go about this would be to go on twitch.com, select a bunch of Overwatch streamers of various ranks, download tons of recent archived streams off their profiles and use image recognition software to detect end of match frames then turn it to text. Quite a bit a work tho.

=ow1ow2
There used to be Overwatch. Then there was Overwatch 2, "season" count restarted. Then they dropped the "2", season count restarted again. On this pages when referring to specific seasons I will use e.g. "OW2 S17" for Overwatch 2 S17 and just "S4" for Overwatch current count. Overwatch 1 doesn't really come up.

=learning-rate
Most influential ranking system parameter in terms of how much you will gain or lose on average per match. K-factor in Elo, _tau_ in TrueSkill and Weng&Lin, floor on RD in Glicko.

=negbin
<img src='!negbin-fit-means.jpg'>
Negative Binomeal Distribution. Just picked what felt appropriate from something exponential. Looks like that above under the fit.

=inactivity-string
Player either did not yet join Overwatch or was no longer an active agent (effectively did not exist), which I don't care to model.

=global-pop-effect
For instance, players in Spain may rarely get matched with players in Finland. But they will both play with Germans, indirectly affecting each other. If there is a noticeable difference between those pools, there will be some kinda (averaging, I guess) dynamic.

=tier-division
- Rank Tier, like Silver or Master. In Chess more known as a "Class" (with class distance being 200 points in classic federations).
- Division (Overwatch specific) is 1/5th of a Tier (a subdivision if you will...). Silver 5 is bottom division in Silver and Silver 1 is top.

=elo-based
Rough description: lose points on loss, gain points on win. How much depends on your win probability (surprises move you move, expected outcomes less). Outcome of the match is the only thing that matters, not what you did in the match, not kills, not personal stats. Once you reach correct skill estimate, no further grind shall matter, only legitimate skill improvements.

=sbmm
Skill Based Matchmaking - matchmaking based on players skill, with the goal of making fair / good competitive quality matches.

=mmr-similar-std
Overwatch internal MMR scale is most likely "standardized". Scaled or re-scaled in such a way that if you calculate std.dev. it'll be 1 and mean will be 0. This can be done with zero effective difference to actual match MMR calculations as long as all the appropriate ranking and MM system parameters are also scaled proportionally. It doesn't stay "standard" forever tho: players play and move around, soft resets happen and so on. But it can stay somewhat close to standard.

=morgan-tweet
Link: [https://x.com/SrslyPaladin/status/1845994253945811213](https://x.com/SrslyPaladin/status/1845994253945811213)
<img src='!morgan-tweet.jpg' height=250>

=tier-arithmetic
Platinum+Diamond is 10 divisions. Gold 2 we can take at either 0% or 100%. Same for Master 5. So 11 divisions for narrowest choice or 13 for widest. 1 division spans 2/11 or 2/13. Then multiply by 5 to get a tier span.

=mu0-relevance
In the real world `mu0` becomes relevant sometime after the game initial release. It becomes a tough call where to put new players in an already distributed population.

=normal-bells-vs-logit
<img src='!normal-vs-logistic.jpg' width=380>

Hate to put stuff this technical and theoretical at the start but probably got to.

For most of the page I'll use "Elo" and "classic Elo" terms interchangeably to mean initial formulation of Elo system by Arpad Elo based on Normal curves (typically understood as a _Thurstone-Mosteller model_). Later implementations and some derivative systems (e.g. Glicko) instead use Logistic curve. While being _very_ similar in practice (image above), the fundamental assumptions of the Logistic comes from _Zermelo / Bradley-Terry model_ which is not based on Normal curves but rather on ratios between 2 values. This puts reasoning about Performance Distribution as a Normal and as the model "basis" on shaky ground (in context of Logistic).

That said, the main system I end up using for the sim is one based on Normals too so w/e.

=sbmm-compensate
Lobby balancing is distributing players fairly between teams. Put strongest player on team A, second strongest on team B... that type of thing. And by compensation I mean if one team has an overly high rated player then the other team might also have one, or several not as high but somewhat high ones. These would be MM specific implementation details.

=other-normals
**Purple Bells** are the ones in question. Clickable image.
<img src='!many-bells.png'>

=arpad-parity
<img src='!arpad-200.jpg'>

From "The Rating of Chessplayers, Past and Present" by Arapd Elo. I don't believe it was ever strictly _fit_ to historic data. 200 points and 76% probability at that distance was just "good enough" and post Elo ranks didn't expand or shrink around the mean too drastically (to adapt to mismatch). Not to mention prior systems were not unified anyway so it's a moot consideration.

=wenglin-beta
_Important caveat!_ Weng&Lin β param denotes performance deviation of the entire team, not one of an individual player.

=wenglin
Ranking system based on paper [A Bayesian Approximation Method for Online Ranking](https://jmlr.csail.mit.edu/papers/volume12/weng11a/weng11a.pdf), often also referred to as **OpenSkill**. Very similar to TrueSkill but faster computationally. Also doesn't have any patents or trademarks attached to it like TrueSkill (the patent is maybe inconsequential, I'm no lawyer).

=in-match-perf
Any individual statistics like kills, deaths, which hero was played or any conceivable detail that happens inside the match.

=distribute-anim
<video src='!distribute-anim.mp4' controls></video>
[distribute-anim.mp4](!distribute-anim.mp4) Won't bore you (and myself) with descriptions of any specific stats, sharing just because it looks amusing. This was for my reference to monitor state of things as it runs. Sudden changes are: season cycles (new players entering pool) and something akin to soft reset before one more full season.

=why-frozen
We run the matchmaker globally for the entire population rather than specifically for the subject to avoid introducing unnatural matchmaking bias (bias as to how the subject MMR compares to other match members across all his matches). We do not however need to run the irrelevant matches as we already have target representative population state after initial distribution. Also compute performance reasons (scripting language, yes that's a very bad fit for a sim). I did do a full run as well, with a soft reset strategy that _maybe_ mimics Overwatch, see [sim variants](#sim-variants) section.

=calibrated-uncertainty
A low value that a player expected to have after many matches played. We can pick it from top activity players in the population.

=draw-performance
This is just something that _maybe_ helps wrap your head around it. It helped me at least. Basically, since we know the true skills and we have a measure of how much performance can vary, we define Performance as Normal distribution centered at Skill (which we've drawn before). Meaning that it most likely will be at Skill but could be a bit away and rarely far away. Then for each player we draw from that distribution to materialize performance. So now we know exact performances as well. We sum them within teams and we compare those 2 sums. Team with larger sum wins. Sounds different and maybe the better way to do it, yet it is mathematically equivalent generative process to biased coin flip (or "Bernoulli draw"), just more steps.

Some visual aid: see Purple Bells in [this image](!many-bells.png).

=activity-model-note
Something that will be used to decide how many games any particular player will play in a single "season". See [section](#activity-model) on it.

=performance-1
Noise inherent to the game and to a human person. Even if we had a clear view onto someones true skill, their match to match, day to day performance is still going to vary around it. Bad day, bad synergies/matchups and game rng (think dice versus wrestling). This is what this models. Global system parameter, see [Performance](#perf-vs-skill). Not to be confused with rank uncertainty (concept in later systems).

=mmr-nudge
How big of a nudge is a complicated calculation. It's simple enough in classic Elo (`new_mmr = current_mmr - k*(outcome-probability)` where `outcome` is 1 (Win) or 0 (Loss) and `k` is Elo step size picked by admin) but it's much more involved in derivative systems (although similar "in spirit"). Generally depends on how surprising the outcome is, individual uncertainties and total uncertainty in the match.

=mmr-at-0
For the ranking system this means "Okay I know nothing about this person, I'm going to assume it's an average player. I am quite uncertain about it tho, as far as I know there is a 15% chance this guy is Diamond or higher (for example)." As this player plays more matches, the ranking system adjusts the estimate (MMR) and shrinks down uncertainty (so, becomes more certain).

=rank-mmr
Matchmaking Rank or MMR - rank that is directly used by the game match making algorithm to inform creation of fair matches. Oftencase visible "rank" is a separate value from MMR. In Overwatch 2 past Season 9 (Feb 12, 2024), and as of this article date, visible rank should map to backend MMR 1 to 1 ([source 1](https://www.youtube.com/watch?v=d_Ut8pCH9QM&t=782s), [source 2](https://www.youtube.com/watch?v=BOILFbXXQhU&t=1172s)). This to my understanding means, say, "Gold 3 86%" player would **always** be strictly below "Gold 3 87%" player, or alternatively two "Gold 3 50%" players would have the same MMR (within visible rounding bounds).

=draw-normal
Drawing from a Normal distribution is essentially picking a random number that is more likely to be near specified average than farther from it. Typically when you draw a random number it comes from a _Uniform_ distribution where chance of any specific number is exactly same as any other (things like generators on the websites or default `rand()` function in a programming language).

=b2
<bspan style='width:45px'>46%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>41%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>32%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>49%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>47%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>45%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>34%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>21%</bspan> chance for G5 team vs P5

β=2, 6v6, _known_ Skill (no uncertainty), just Performance noise β

=b05sigma
<bspan style='width:45px'>46%</bspan><bspan style='width:55px'>(46%)</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>39%</bspan><bspan style='width:55px'>(41%)</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>29%</bspan><bspan style='width:55px'>(32%)</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>5%</bspan><bspan style='width:55px'>(8%)</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>0.05%</bspan><bspan style='width:55px'>(0.24%)</bspan> chance for G5 team vs P5

β=0.5, 6v6, in parentheses probabilities with calibrated uncertainties (σ=0.3) included in calculation.

=b05
<bspan style='width:45px'>35%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>17%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>2.87%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>46%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>39%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>29%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>5%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>0.05%</bspan> chance for G5 team vs P5

β=0.5, 6v6, _known_ Skill (no uncertainty), just Performance noise β

=b02
<bspan style='width:45px'>17%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>0.88%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>0.00%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>39%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>25%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>9%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>0.00%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>0.00%</bspan> chance for G5 team vs P5

β=0.2, 6v6, _known_ Skill (no uncertainty), just Performance noise β

=b13
<bspan style='width:45px'>44%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>36%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>23%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>48%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>46%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>42%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>26%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>10%</bspan> chance for G5 team vs P5

β=1.3, 6v6, _known_ Skill (no uncertainty), just Performance noise β

=b1
<bspan style='width:45px'>42%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>32%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>17%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>48%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>45%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>39%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>21%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>5%</bspan> chance for G5 team vs P5

β=1, 6v6, _known_ Skill (no uncertainty), just Performance noise β

=b04
<bspan style='width:45px'>32%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>12%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>0.88%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>45%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>37%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>25%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>1.99%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>0.00%</bspan> chance for G5 team vs P5

β=0.4, 6v6, _known_ Skill (no uncertainty), just Performance noise β

=b06
<bspan style='width:45px'>38%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>21%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>6%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>46%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>41%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>32%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>9%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>0.30%</bspan> chance for G5 team vs P5

β=0.6, 6v6, _known_ Skill (no uncertainty), just Performance noise β

=b25
<bspan style='width:45px'>47%</bspan> chance you will perform <1 division> better than your Skill\
<bspan style='width:45px'>42%</bspan> chance you will perform <2.5 divisions> better than your Skill\
<bspan style='width:45px'>35%</bspan> chance you will perform <1 tier> better than your Skill

<bspan style='width:45px'>49%</bspan> chance for P5 team (but one guy is G1) vs P5\
<bspan style='width:45px'>48%</bspan> chance for P5 team (but one guy is G3.5) vs P5\
<bspan style='width:45px'>46%</bspan> chance for P5 team (but one guy is G5) vs P5\
<bspan style='width:45px'>37%</bspan> chance for G3.5 team vs P5\
<bspan style='width:45px'>26%</bspan> chance for G5 team vs P5

β=2.5, 6v6, _known_ Skill (no uncertainty), just Performance noise β