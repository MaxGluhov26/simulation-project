# Input modelling and sampling algorithms

Every random quantity in the festival is built from uniform draws, $U \sim U(0,1)$, in
[`festival_sim/sampler.py`](../festival_sim/sampler.py). This page derives each one. Times are in minutes.

**Contents:** [fitting the data](#1-fitting-the-data) · [methods](#2-the-building-blocks) · [arrivals](#3-arrivals) ·
[gate](#4-the-entrance) · [stages](#5-stages) · [stations](#6-stations) · [food](#7-food-court) ·
[choices](#8-yes-or-no-decisions) · [summary](#9-summary)

## 1. Fitting the data

Two inputs come with 100 observations each ([`data/`](../data/)): the gaps between friend-group arrivals and
the length of a MainStage show.

### Exponential maximum likelihood

For $f(x;\lambda)=\lambda e^{-\lambda x}$, $x \ge 0$:

$$L(\lambda)=\prod_{i=1}^{n}\lambda e^{-\lambda x_i}, \qquad \ell(\lambda)=n\ln\lambda-\lambda\sum x_i$$

$$\ell'(\lambda)=\frac{n}{\lambda}-\sum x_i=0 \quad\Rightarrow\quad \hat\lambda=\frac{1}{\bar x}=0.7293$$

### Normal maximum likelihood

$$\ell(\mu,\sigma^2)=-\frac n2\ln(2\pi)-\frac n2\ln\sigma^2-\frac{1}{2\sigma^2}\sum(x_i-\mu)^2$$

$$\frac{\partial\ell}{\partial\mu}=\frac{1}{\sigma^2}\sum(x_i-\mu)=0 \quad\Rightarrow\quad \hat\mu=\bar x=45.90$$

$$\frac{\partial\ell}{\partial\sigma^2}=-\frac{n}{2\sigma^2}+\frac{1}{2\sigma^4}\sum(x_i-\mu)^2=0
\quad\Rightarrow\quad \hat\sigma^2=\frac1n\sum(x_i-\bar x)^2,\ \hat\sigma=8.93$$

### Gumbel-min maximum likelihood

The show lengths are left-skewed, so the normal is compared with the minimum extreme-value distribution,
$f(x)=\frac1\beta e^{z-e^z}$ with $z=(x-\mu)/\beta$.

$$\ell(\mu,\beta)=-n\ln\beta+\sum z_i-\sum e^{z_i}$$

Setting both derivatives to zero gives

$$\hat\mu=\hat\beta\ln\left(\frac1n\sum e^{x_i/\hat\beta}\right), \qquad
\hat\beta=\frac{\sum x_i e^{x_i/\hat\beta}}{\sum e^{x_i/\hat\beta}}-\bar x$$

The second equation has no closed-form solution, so it is solved numerically: $\hat\mu=50.13$, $\hat\beta=7.86$.

### Goodness of fit

The Kolmogorov-Smirnov test uses adjusted statistics because the parameters were estimated from the same data.

| Sample | Family | Adjusted statistic | 95% critical value | Bootstrap p-value | Verdict |
|---|---|---|---|---|---|
| Arrival gaps | Exponential | 0.89 | 1.094 | 0.18 | kept |
| Show length | Normal | 1.03 | 0.895 | 0.007 | rejected |
| Show length | Gumbel-min | n/a | n/a | 0.31 | kept |

Histograms, Q-Q plots and CDF comparisons are in section 2 of the [notebook](../Festival_Simulation.ipynb).

## 2. The building blocks

**Inverse transform.** Set $U = F(x)$ and solve for $x$.

**Box-Muller.** From $U_1,U_2$:
$Z_1=\sqrt{-2\ln U_1}\cos 2\pi U_2$ and $Z_2=\sqrt{-2\ln U_1}\sin 2\pi U_2$ are two independent $N(0,1)$ values.
The second is cached for the next call. A normal value is $\mu+\sigma Z$. Where the quantity is a time, negative
values are rejected and redrawn.

**Composition.** One uniform picks the component, then that component is sampled.

**Acceptance-rejection.** Draw a candidate from an easy density and keep it with probability $f/t$, where $t \ge f$.

## 3. Arrivals

**Exponential gaps** (all three visitor types). $U = 1-e^{-\lambda x}$ gives $x=-\ln(1-U)/\lambda$.

| Stream | Rate per minute | Where it comes from |
|---|---|---|
| Friend groups | 0.7293 | fitted above |
| Couples | $60/60 = 1$ | 60 couples an hour |
| Singles | $500/420 = 1.19$ | 500 a day, arriving 09:00 to 16:00 |

**Friend-group size**, discrete uniform on 3 to 6: $N=3+\lfloor 4U\rfloor$.

## 4. The entrance

**Ticket scan** $\sim U(1.5, 3)$: $x = 1.5+1.5U$.

**Security check**, exponential with mean 2: $x=-2\ln(1-U)$.

Automatic gates remove the ticket scan and keep the security check.

## 5. Stages

### MainStage show length: Gumbel-min

$$F(x)=1-\exp\left(-e^{(x-\mu)/\beta}\right) \quad\Rightarrow\quad x=\mu+\beta\ln\left(-\ln(1-U)\right)$$

with $\mu=50.13$, $\beta=7.86$. Values at or below zero (about 0.2%) are redrawn.

### SideStage show length

$U(20,30)$: $x=20+10U$.

### DJ stage stay: acceptance-rejection

$$f(x)=\begin{cases}\dfrac{x-20}{600} & 20\le x<40\\[4pt] \dfrac{60-x}{600}+\dfrac1{30} & 40\le x<50\\[4pt] \dfrac{60-x}{600} & 50\le x\le 60\end{cases}$$

The maximum is at $x=40$: $f(40)=1/15$. Take the flat envelope $t(x)=1/15$ on $[20,60]$.

$$c=\int_{20}^{60}t(x)\,dx=\frac{40}{15}=\frac83, \qquad r(x)=\frac{t(x)}{c}=\frac1{40}$$

1. Draw a candidate $Y=20+40U_1$.
2. Accept it if $U_2\le f(Y)/t(Y)=15f(Y)$, otherwise start again.

A candidate is accepted with probability $1/c=3/8$, so a sample costs $8/3$ candidates and $16/3$ uniforms on average.

## 6. Stations

### Photo session: piecewise inverse transform

$f(x)=x/6$ on $[1,2)$, $x/5+1/8$ on $[2,3)$, $1/8$ on $[3,4)$. Integrating piece by piece:

$$F(x)=\begin{cases}\dfrac{x^2-1}{12} & 1\le x<2 \quad (F(2)=1/4)\\[4pt] \dfrac{x^2}{10}+\dfrac x8-0.4 & 2\le x<3 \quad (F(3)=7/8)\\[4pt] \dfrac x8+\dfrac12 & 3\le x\le 4\end{cases}$$

Solving $U=F(x)$ on each piece (positive root in the middle one):

$$x=\begin{cases}\sqrt{1+12U} & U<1/4\\[4pt] \dfrac{-5+\sqrt{25+640(U+0.4)}}{8} & 1/4\le U<7/8\\[4pt] 8(U-1/2) & U\ge 7/8\end{cases}$$

### Phone charging: a distribution that depends on another draw

1. Battery level $B\sim N(40,15^2)$ by Box-Muller, clamped to $[0,99]$.
2. Set $\alpha=100/(100-B)$.
3. The charging time has density $f(t)=\frac{\alpha}{40^\alpha}(40-t)^{\alpha-1}$ on $[0,40]$.

$$F(t)=\int_0^t f = 1-\left(\frac{40-t}{40}\right)^{\alpha} \quad\Rightarrow\quad t=40\left(1-(1-U)^{1/\alpha}\right)$$

A fuller battery gives a larger $\alpha$ and so a shorter charge; the mean is $40/(\alpha+1)$.

### Merch tent

Service time $U(2,6)$: $x=2+4U$. The basket is four independent yes-or-no draws per person:
shirt (0.8, 100 NIS), cap (0.4, 50), flag (0.9, 40), band shirt (0.3, 200).

### Body art: composition

One uniform picks the design, then its own sampler gives the duration.

| Design | Probability | Duration | Sampler | Satisfaction if liked |
|---|---|---|---|---|
| Glitter | 0.3 | $N(15,3^2)$ | Box-Muller | +0.8 (p = 0.7) |
| Neon | 0.3 | exponential, mean 12 | $-12\ln(1-U)$ | +1.2 (p = 0.6) |
| Henna | 0.4 | $U(17,22)$ | $17+5U$ | +0.7 (p = 0.8) |

## 7. Food court

| Quantity | Distribution | Sampler |
|---|---|---|
| Restaurant | burger 3/8, pizza 1/4, Asian 3/8 | discrete inverse transform |
| Ordering at the cashier | $N(5,1.5^2)$ | Box-Muller |
| Preparation, pizza | $U(4,6)$ | $4+2U$ |
| Preparation, burger | $U(3,4)$ | $3+U$ |
| Preparation, Asian | $U(3,7)$ | $3+4U$ |
| Eating | $U(15,35)$ | $15+20U$ |

## 8. Yes-or-no decisions

Each is one Bernoulli draw, true when $U<p$.

| Decision | p |
|---|---|
| Friend group plans to stay overnight | 0.7 |
| Visitor eats lunch that day | 0.7 |
| Each diner dislikes the dish (-0.6) | 0.4 |
| Each person enjoys a show (otherwise -1) | 0.5 |
| Each person likes their photo: +2 and buys a print | 0.7 |
| Otherwise, annoyed by the photo (-0.5) | 0.5 |
| Each of the 10 furthest MainStage groups walks out | 0.5 |

An enjoyed show adds $(G-1)/2+(T-1)/19$, where $G$ is the genre weight (mainstream 3, indie 2, electronic 1)
and $T$ is the clock hour at which it ended.

## 9. Summary

| Method | Used for | Uniforms per value |
|---|---|---|
| Inverse transform | exponential, uniform, discrete, Gumbel-min, photo, charging time | 1 |
| Box-Muller | battery, cashier, glitter body art | 1 on average |
| Composition | body-art design, then duration | 2 |
| Acceptance-rejection | DJ stage stay | 16/3 expected |

The [tests](../tests/test_sampler.py) compare the samplers' empirical means and supports with theory.
