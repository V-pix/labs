# Практическая работа № 3. Основное задание (без исследования Dropout)
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import tensorflow as tf
from keras import Sequential, layers, callbacks, regularizers
from keras.optimizers import Adam
from pathlib import Path

SEED = 42
EPOCHS = 180
BATCH = 128
OUT = Path('practice3_main_results')
OUT.mkdir(exist_ok=True)

(x, y), (x_test, y_test) = tf.keras.datasets.cifar10.load_data()
x = x.astype('float32') / 255.0
x_test = x_test.astype('float32') / 255.0
y = tf.keras.utils.to_categorical(y, 10)
y_test = tf.keras.utils.to_categorical(y_test, 10)
idx = np.random.default_rng(SEED).permutation(len(x))
x_train, y_train = x[idx[5000:]], y[idx[5000:]]
x_val, y_val = x[idx[:5000]], y[idx[:5000]]
print(x_train.shape, x_val.shape, x_test.shape)

def build_model(width):
    model = Sequential(name=f'CNN_{width}')
    model.add(layers.Input((32, 32, 3)))
    model.add(layers.RandomFlip('horizontal', seed=SEED))
    model.add(layers.RandomTranslation(0.125, 0.125, fill_mode='reflect', seed=SEED+1))
    for filters in (width, width*2, width*4, width*8):
        for _ in range(2):
            model.add(layers.Conv2D(filters, 3, padding='same', use_bias=False,
                                    kernel_initializer='he_normal',
                                    kernel_regularizer=regularizers.l2(1e-4)))
            model.add(layers.BatchNormalization())
            model.add(layers.Activation('relu'))
        model.add(layers.MaxPooling2D(2))
    model.add(layers.GlobalAveragePooling2D())
    model.add(layers.Dense(10, activation='softmax'))
    model.compile(optimizer=Adam(0.001), loss='categorical_crossentropy', metrics=['accuracy'])
    return model

def neuron_count(model):
    return sum(int(np.prod(layer.output.shape[1:])) for layer in model.layers
               if isinstance(layer, (layers.Conv2D, layers.Dense)))

rows = []
for width in (16, 24, 32, 48, 64):
    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED)
    model = build_model(width)
    path = OUT / f'cnn_{width}.keras'
    model.summary()
    history = model.fit(x_train, y_train, batch_size=BATCH, epochs=EPOCHS,
        validation_data=(x_val, y_val), verbose=2,
        callbacks=[callbacks.ModelCheckpoint(str(path), monitor='val_accuracy', mode='max', save_best_only=True),
                   callbacks.ReduceLROnPlateau(monitor='val_loss', factor=0.5, patience=8, min_lr=1e-6),
                   callbacks.EarlyStopping(monitor='val_accuracy', mode='max', patience=35)])
    h = pd.DataFrame(history.history)
    h.to_csv(OUT / f'history_{width}.csv', index=False)
    best = int(h.val_accuracy.argmax())
    rows.append(dict(width=width, neurons=neuron_count(model), parameters=model.count_params(),
                     epoch=best+1, train_accuracy=h.accuracy.iloc[best], val_accuracy=h.val_accuracy.iloc[best]))
    pd.DataFrame(rows).to_csv(OUT/'architectures.csv', index=False)
    if rows[-1]['val_accuracy'] >= .925:
        break

results = pd.DataFrame(rows)
eligible = results[results.val_accuracy >= .925]
selected = eligible.sort_values('neurons').iloc[0] if len(eligible) else results.loc[results.val_accuracy.idxmax()]
width = int(selected.width)
model = tf.keras.models.load_model(OUT / f'cnn_{width}.keras')
model.summary()
print(results.to_string(index=False))
print('Выбранная ширина:', width)
train_loss, train_acc = model.evaluate(x_train, y_train, verbose=0)
val_loss, val_acc = model.evaluate(x_val, y_val, verbose=0)
test_loss, test_acc = model.evaluate(x_test, y_test, verbose=0)
print(f'Обучение: {train_acc:.2%}; валидация: {val_acc:.2%}; тест: {test_acc:.2%}')
print(f'Разрыв train/val: {(train_acc-val_acc)*100:.2f} п.п.')
print('Требование 92%:', 'выполнено' if test_acc >= .92 else 'не выполнено')
pd.DataFrame([dict(width=width, neurons=neuron_count(model), parameters=model.count_params(), train_accuracy=train_acc, val_accuracy=val_acc, test_accuracy=test_acc, train_loss=train_loss, val_loss=val_loss, test_loss=test_loss)]).to_csv(OUT/'final_result.csv', index=False)
model.save(OUT/'baseline.keras')

h = pd.read_csv(OUT / f'history_{width}.csv')
for metric, title in [('accuracy', 'Точность'), ('loss', 'Потери')]:
    plt.figure(figsize=(9, 5))
    plt.plot(h.index+1, h[metric], label='Обучение')
    plt.plot(h.index+1, h['val_'+metric], label='Валидация')
    plt.axvline(int(selected.epoch), linestyle='--', label='Лучшая эпоха')
    plt.xlabel('Эпоха'); plt.ylabel(title); plt.title(title); plt.legend(); plt.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(OUT / f'{metric}.png', dpi=180); plt.show()
plt.figure(figsize=(8,5))
plt.plot(results.neurons, results.val_accuracy*100, 'o-')
plt.axhline(92, linestyle='--', label='Цель 92%')
plt.xlabel('Число нейронов'); plt.ylabel('Точность валидации, %'); plt.legend(); plt.grid(alpha=.3)
plt.tight_layout(); plt.savefig(OUT/'architectures.png', dpi=180); plt.show()
