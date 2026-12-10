# %% Homework 4 - Wine classification
# Jacob Dunwoody

# I compared cross validation scores so my choice does not depend on
# subjectively looking at the test set over and over.
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.datasets import load_wine
from sklearn.model_selection import (train_test_split, StratifiedKFold,
                                     cross_val_score, cross_val_predict)
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, ConfusionMatrixDisplay)

# Keep this script and unknown_wine.csv together in HW4.
folder = Path(__file__).resolve().parent
output = folder / 'results'
## output.mkdir(exist_ok=True)

# %% [markdown]
# ## Part 1 Build the model
# I used all 13 chemical measurements to predict the three wine classes.
# I kept 20% of the samples aside for testing and standardized the features
# because measurements such as proline are much larger than measurements like hue.

# %% Part 1 Build the first model
wine = load_wine()
X = wine.data
y = wine.target
names = wine.target_names
print('Samples:', X.shape[0], '| Features:', X.shape[1])
print('Classes:', names)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=4, stratify=y)

# The scaler learns from training samples only. A pipeline also keeps scaling
# inside each training fold when I compare the models below.
baseline = make_pipeline(StandardScaler(), MLPClassifier(
    hidden_layer_sizes=(10, 10, 10), max_iter=5000, random_state=4))
baseline.fit(X_train, y_train)
print('\nBaseline: three hidden layers, 10 nodes each')
print('Training accuracy:', round(baseline.score(X_train, y_train), 3))
# I leave the test set alone until I have chosen the tuned networks.

# %% [markdown]
# ## Part 2 Compare network sizess
# I compared 12 architectures using five fold cross validation on the training
# data. This let me compare layers and nodes without choosing a model based
# on the final test set. Added error bars show how much accuracy varies across folds.

# %% Explore layers and nodes
# I tried 1, 2 and 3 hidden layers, each with 5, 10, 20 or 30 nodes.
# All other settings stay fixed so the arch comparison is the same
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=4)
rows = []
models = {}
for layers in [1, 2, 3]:
    for nodes in [5, 10, 20, 30]:
        architecture = (nodes,) * layers
        model = make_pipeline(StandardScaler(), MLPClassifier(
            hidden_layer_sizes=architecture, max_iter=5000, random_state=4))
        scores = cross_val_score(model, X_train, y_train, cv=cv)
        # Number of fitted weights and biases gives a better size comparison
        # than just counting the nodes.
        sizes = [X.shape[1]] + list(architecture) + [len(names)]
        parameters = sum((a + 1) * b for a, b in zip(sizes[:-1], sizes[1:]))
        label = str(architecture)
        models[label] = model
        rows.append([label, layers, nodes, parameters, scores.mean(), scores.std()])
results = pd.DataFrame(rows, columns=[
    'Architecture', 'Layers', 'Nodes per layer', 'Parameters', 'CV accuracy', 'CV SD'])
print('\nFive fold cross validation results (training data only):')
print(results.round(4).to_string(index=False))
## results.to_csv(output / 'architecture_scores.csv', index=False)

fig, ax = plt.subplots(figsize=(8, 5))
for layers in [1, 2, 3]:
    part = results[results['Layers'] == layers]
    ax.errorbar(part['Nodes per layer'], part['CV accuracy'],
                yerr=part['CV SD'], marker='o', capsize=4,
                label=f'{layers} hidden layer(s)')
ax.axhline(0.9, color='gray', linestyle='--', label='0.90 threshold')
ax.set(xlabel='Nodes per hidden layer', ylabel='Mean validation accuracy',
       title='Wine MLP: five fold accuracy (error bars = one SD)', ylim=(0, 1.04))
ax.set_xticks([5, 10, 20, 30])
ax.legend()
fig.tight_layout()
## fig.savefig(output / 'architecture_accuracy.png', dpi=200)
plt.show()

# %% [markdown]
# ### Performance for each class
# I examined every architecture with mean validation accuracy above 0.90.
# Precision measures how reliable each class prediction is. Recall measures
# how many wines in that class were found. F1 combines precision & recall.
# Missed samples reduce recall and false positives reduce precision.

# %% Class metrics for every arch scoring above 0.90
# Each prediction here comes from a fold that did not train on that sample.
# Rows in the confusion matrix are the actual classe and columns are predictions.
metric_rows = []
for _, row in results[results['CV accuracy'] > 0.9].iterrows():
    label = row['Architecture']
    predicted = cross_val_predict(models[label], X_train, y_train, cv=cv)
    cm = confusion_matrix(y_train, predicted, labels=[0, 1, 2])
    print('\nArchitecture:', label)
    print('Out of fold confusion matrix:\n', cm)
    print(classification_report(y_train, predicted, target_names=names,
                                digits=3, zero_division=0))
    report = classification_report(y_train, predicted, output_dict=True,
                                   zero_division=0)
    for c in range(3):
        values = report[str(c)]
        metric_rows.append([label, names[c], values['precision'],
                            values['recall'], values['f1-score'], values['support']])
        missed = cm[c].sum() - cm[c, c]
        false_positives = cm[:, c].sum() - cm[c, c]
        print(f'{names[c]}: {missed} missed; {false_positives} other wines '
              'incorrectly assigned to this class.')
##     pd.DataFrame(cm, index=names, columns=names).to_csv(
##         output / f'confusion_{row["Layers"]}layers_{row["Nodes per layer"]}nodes.csv')
## pd.DataFrame(metric_rows, columns=['Architecture', 'Class', 'Precision',
##     'Recall', 'F1', 'Support']).to_csv(output / 'all_high_accuracy_metrics.csv', index=False)

# %% [markdown]
# ### Three tuned models and a separate test set
# I compared the best depths for 10, 20 and 30 nodes per layer. I picked the
# final model using validation accuracy before looking at the test results.
# Extra layers are helpful only if they improve performance on any unseen samples.

# %% Extra comparison Three tuned networks with different node counts
# I keep the best depth for 10, 20 and 30 nodes. Ties go to fewer parameters.
# These choices use validation accuracy, not just the test score.
selected = []
for nodes in [10, 20, 30]:
    best = results[results['Nodes per layer'] == nodes].sort_values(
        ['CV accuracy', 'Parameters'], ascending=[False, True]).iloc[0]
    selected.append(best)
selected = pd.DataFrame(selected).sort_values(
    ['CV accuracy', 'Parameters'], ascending=[False, True])
final_label = selected.iloc[0]['Architecture']
print('\nThree tuned candidates:\n', selected.round(4).to_string(index=False))
print('\nMy final architecture:', final_label)
print('I chose the highest validation accuracy among these three candidates. '
      'When scores tie, I prefer fewer fitted parameters because a larger '
      'network adds complexity without improving validation accuracy.')

fig, axes = plt.subplots(1, 3, figsize=(12, 4))
test_rows = []
for ax, (_, row) in zip(axes, selected.iterrows()):
    label = row['Architecture']
    model = models[label]
    model.fit(X_train, y_train)
    predicted = model.predict(X_test)
    score = accuracy_score(y_test, predicted)
    test_rows.append([label, row['CV accuracy'], score])
    print(f'\nHeld out test results for {label}: accuracy = {score:.3f}')
    print(classification_report(y_test, predicted, target_names=names,
                                digits=3, zero_division=0))
    ConfusionMatrixDisplay.from_predictions(y_test, predicted,
        display_labels=names, ax=ax, colorbar=False, cmap='Blues')
    ax.set_title(f'{label}\nTest accuracy: {score:.3f}')
fig.tight_layout()
## fig.savefig(output / 'three_tuned_confusion_matrices.png', dpi=200)
plt.show()
## pd.DataFrame(test_rows, columns=['Architecture', 'CV accuracy', 'Test accuracy']).to_csv(
##     output / 'three_tuned_models.csv', index=False)
print('\nPrecision describes how often a class prediction is correct. Recall '
      'describes how many actual members of that class were recovered. '
      'F1 balances both. A high overall accuracy can still hide errors '
      'within individual classes; the reports above show where they occur.')
print('Several architectures may work well because the scaled wine features '
      'separate the classes effectively. The test set contains only 36 wines, '
      'so a difference of one prediction changes accuracy by about 2.8 percentage points.')

# %% [markdown]
# ## Part 3 Apply the model
# I used predictproba to estimate the probability of each wine class.
# A close split between classes means the prediction is less decisive.
# I also compared predictions from the three tuned networks to see where
# the result depends on the network size. The CSV target column is excluded.

# %% Part 3 Predict the unk wines
unknown = pd.read_csv(folder / 'unknown_wine.csv')
# The supplied CSV has a target column. I exclude it completely from the
# predictors and do not use it to train or choose any model.
unknown_X = unknown[wine.feature_names].to_numpy()
# After evaluation, I refit the chosen arch on all labeled wine data.
final_model = models[final_label]
final_model.fit(X, y)
prediction = final_model.predict(unknown_X)
probability = final_model.predict_proba(unknown_X)
probability_table = pd.DataFrame(probability,
    columns=[f'P(class_{c})' for c in final_model.classes_])
probability_table.insert(0, 'Sample', np.arange(1, len(unknown) + 1))
probability_table.insert(1, 'Predicted class', prediction)
print('\nUnknown wine predictions and probabilities:')
print(probability_table.round(4).to_string(index=False))
## probability_table.to_csv(output / 'unknown_wine_predictions.csv', index=False)

# See whether the other two tuned networks agree on the unknowns.
agreement = pd.DataFrame({'Sample': np.arange(1, len(unknown) + 1)})
for label in selected['Architecture']:
    models[label].fit(X, y)
    agreement[label] = models[label].predict(unknown_X)
agreement['All three agree'] = agreement.iloc[:, 1:].nunique(axis=1) == 1
## agreement.to_csv(output / 'unknown_model_agreement.csv', index=False)
print(f'\nAll three tuned models agree on {agreement["All three agree"].sum()} '
      f'of {len(unknown)} unknown samples.')
print(f'{(probability.max(axis=1) < 0.8).sum()} samples have a largest predicted '
      'probability below 0.80. These are less decisive predictions and deserve '
      'closer inspection. Probabilities are model estimates, not guarantees.')
print('Predicted class counts:', pd.Series(prediction).value_counts().sort_index().to_dict())
## print('\nResults saved in:', output)

# %% [markdown]
# ## Results and interpretation
# 
# All 12 architectures exceeded 0.90 mean validation accuracy. The best mean score was 0.993 for three layers of 30 nodes.
# The 3 layer, 20 node network scored 0.979 and the 1 layer, 10 node network scored 0.972. Increasing network size did not improve every result, so I would not assume that adding layers always helps. 
# I selected the 30 node, 3 layer model because it had the highest mean validation score. The smaller networks remain reasonable alternatives when simplicity matters. 
# 
# All three tuned models correctly classified the 36 wines. For each test class, precision, recall, & F1 were therefore 1.
# There were no missed members or false positives. The out of fold reports above are just ok and show why it is useful to examine performance beyond one small test split. 
# For each architecture, the printed missed class and false positive counts identify whether errors affect recall, precision, or both.
# 
# The final model predicted 59 unknown wines as class 0, 71 as class 1 and 48 as class 2. 
# All three tuned networks agreed on all 178 samples, and every final model prediction had a maximum probability of at least 0.80. 
# This tells me it has consistent predictions across these architectures. However, it doesn't prove that the unknown labels are correct or that the probabilities are calibrated. 
# The supplied target column I excluded from both model fitting and model selection.
