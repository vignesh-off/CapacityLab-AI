# Capacity Lab in two minutes

**First 30 seconds.** Show north. Calculate 30 GB free divided by 3 GB/day by hand. Point to 10 May. Double growth and compare with 5 May. This is a what-if estimate.

**Next 30 seconds.** Ask “What if daily storage growth doubles?” The encoder chooses an intent. Ordinary Python validates the controls and computes the date. Switch to south. A zero growth rate must not produce a made-up date.

**Next 30 seconds.** Save a note twice. The same payload produces only one row. Open Fleet watch. Distinguish tenants already full from those predicted to fill. The backtest excludes tenants with a prior crossing.

**Final 30 seconds.** Open Backtest. Explain why the estimate stops reading data at the cutoff. Future observations are only for scoring. Using them to fit the slope leaks the answer into the prediction.

In Tanglish, April 30 varaikkum irukkura data vechu predict pannuvom. May data answer check panna mattum use pannuvom. Predict pannumbodhe May data use panna adhu data leakage.

## Interview practice

Why can a median slope beat linear regression on imports but miss a sustained ramp? An isolated change affects few daily differences. A permanent change can take several days to move the median. Show both patterns before picking a method.

## Independent exercise

Add a seven-day lookback as a third method. Keep the original cutoff fixed. Report coverage and errors on the common eligible subset, then design a new unseen synthetic dataset before drawing conclusions.

This is an AI-assisted prototype. Explain which tests and changes you personally completed.
