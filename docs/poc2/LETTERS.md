# Cartas a proveedores

**Ninguna se ha enviado.** Las tres primeras son versiones finales: solo falta completar lo que va entre corchetes. La japonesa conviene
que la lea una persona nativa. Canales comprobados el 30-12-2026.

| | Destinatario | Canal oficial | Para qué | Estado |
|---|---|---|---|---|
| 1 | TMDB | [Formulario comercial](https://www.themoviedb.org/api-for-business), o el correo de ventas de sus [preguntas frecuentes](https://developer.themoviedb.org/docs/faq) | Precio y garantías sobre imágenes | **Final** |
| 2 | TVmaze | Correo de su [página de planes](https://www.tvmaze.com/api/plans) | Qué licencia cubre las imágenes | **Final** |
| 3 | Annict | Correo del [artículo 17](https://annict.com/terms/api) de las condiciones de la API | Tres usos que las condiciones no aclaran | **Final** |
| 4 | Titulares de derechos (plantilla) | Cada empresa | Permiso para el póster | Borrador |
| 5 | しょぼいカレンダー | Por identificar | Uso comercial como reserva | Borrador |
| 6 | MADB | Por identificar | Alcance de sus condiciones | Borrador |
| 7 | アニメ大全 | Por identificar | Posible acuerdo | Borrador |

No hay carta para TheTVDB: sus condiciones excluyen las imágenes.

**Antes de enviar:** decidir quién firma (persona o empresa), el país y el correo de respuesta. TMDB pide expresamente el país.

**Qué ha cambiado.** Se han quitado las preguntas que las propias condiciones ya responden:
- **Annict:** el uso comercial y guardar los datos están permitidos sin permiso (art. 3 y 7).
- **TMDB:** sin contrato no hay uso comercial, la copia dura seis meses como máximo y no garantiza derechos de terceros. Se pregunta si el
  contrato cambia esos puntos.
- **TVmaze:** tiene planes de pago sin «compartir igual», desde 250 USD al mes. Se pregunta si incluyen las imágenes.

## 1. TMDB

> **Subject: Commercial API licence – anime catalogue app ([country])**
>
> Hello,
>
> We are based in [country] and are preparing a commercial app where people browse and track anime. We would like to license TMDB data and
> images. We expect about [number] monthly users in the first year. We will not offer a public API or resell data.
>
> We have read your API Terms of Use. Could you tell us how a commercial agreement would change them on these points?
>
> 1. **Price:** the fee for our size, and what makes it change.
> 2. **Images:** does the licence cover showing posters and backdrops in a paid or ad-supported app, in every country?
> 3. **Third-party rights:** the public terms exclude any warranty of non-infringement. Does the commercial agreement include one, or an
>    indemnity, for images? If not, who answers a claim from a rights holder?
> 4. **Storage:** does the six-month cache limit still apply, and what must we delete when the agreement ends?
> 5. **Takedowns:** how do you tell customers that an image has been removed?
> 6. **Recommendations:** the terms exclude machine learning. Would suggesting titles by shared genre or studio, without training a model,
>    be allowed?
>
> A sample agreement would help us a great deal.
>
> Thank you,
> [name, role, company, website]

*Pregunta precio, alcance de las imágenes, quién responde ante una reclamación, plazos de copia, retiradas y recomendaciones.*

## 2. TVmaze

> **Subject: Startup or Small Business API plan – licence for images**
>
> Hello,
>
> We are preparing a commercial anime catalogue app, based in [country], and are considering one of your paid API plans. Our main interest is
> show posters. Before choosing, we would like to understand what the licence covers:
>
> 1. Do the CC BY licence (Startup) and the TVmaze License (Small Business) apply to **images**, or only to data?
> 2. Your copyright policy accepts images made for distribution, such as press photos. Do you record the source of each image, and can
>    customers see it? This matters to us for Japanese anime.
> 3. In your forum (thread 6552) you advise linking to your image URLs, so that you handle takedowns. Is that also the arrangement for paid
>    plans? If a rights holder complains to us, what would you do?
> 4. May we keep a copy of the images on our servers under a paid plan?
> 5. With a paid plan, is our own database, which combines several sources, free of any ShareAlike obligation?
> 6. Could you send us the text of the TVmaze License?
>
> Thank you,
> [name, role, company, website]

*Pregunta si los planes de pago cubren las imágenes, de dónde proceden, quién gestiona las retiradas y si desaparece «compartir igual».*

## 3. Annict

> **件名：Annict APIの商用利用に関する確認のお願い**
>
> Annict ご担当者様
>
> 突然のご連絡失礼いたします。[会社名・氏名]と申します。
> アニメ作品を検索・記録できる商用アプリを検討しており、作品情報の取得にAnnict APIを利用したいと考えております。
> API利用規約を拝読し、商用利用（第3条）と作品情報の保存（第7条）が認められていることを確認いたしました。
> そのうえで、判断に迷う点が3つあり、ご確認をお願いできますでしょうか。
>
> 1. 第6条について：利用者が自分の視聴記録をファイルに書き出す機能に、作品名と放送時期を含めることは問題ないでしょうか。書き出せるのは本人が記録した作品だけです。
> 2. 第9条について：ジャンルやシリーズの一致など、決まった規則でおすすめ作品を表示する機能は「AI・機械学習での利用」に当たりますか。モデルの学習は行いません。
> 3. 事前調査として、欠損率などの集計結果を公開のGitHubリポジトリに掲載する予定です。作品名などのデータは含みません。問題があればお知らせください。
>
> また、差し支えなければ、REST API V2の公開時期の目安と、現行のGraphQL APIを今後も利用できる見込みについてお聞かせください。
>
> データの再配布や公開APIの提供は行いません。取得は1件ずつ間隔を空けて行い、出典としてAnnictを表示することも検討しております。
> お忙しいところ恐れ入りますが、よろしくお願いいたします。
>
> [会社名・氏名・ウェブサイト・連絡先]

*Dice que hemos leído las condiciones y pregunta por tres dudas: exportar el historial propio con títulos, recomendaciones por reglas fijas
y publicar estadísticas. Añade el calendario de la nueva API.*

## 4. Titulares de derechos (plantilla)

> **件名：アニメ作品「[作品名]」キービジュアルの使用許諾のお願い**
>
> [会社名] ライセンスご担当者様
>
> 突然のご連絡失礼いたします。[会社名]の[氏名]と申します。
> アニメ作品を紹介する商用アプリを準備しており、作品ページに「[作品名]」のキービジュアルを掲載したく、ご連絡いたしました。
>
> - 使用する画像：キービジュアル1点（ご指定のもの）
> - 使用場所：アプリおよびウェブサイトの作品紹介ページ
> - 対象地域：[国・地域]
> - 期間：[開始日]から[期間]
> - 加工：表示サイズの調整のみ
> - 権利表記：ご指定の表記を掲載
> - 第三者への再配布：行いません
>
> つきましては、許諾の可否、使用料、条件をお教えいただけますでしょうか。
> 貴社が窓口でない場合は、ご担当の会社様をご教示いただけますと幸いです。
> 掲載後にご要望があれば、速やかに画像を取り下げます。
>
> よろしくお願いいたします。
> [会社名・氏名・連絡先]

*Pide permiso para una imagen por obra: uso, territorio, plazo, precio y crédito. Ofrece retirarla si lo solicitan.*

## 5. しょぼいカレンダー

> **件名：番組データの商用利用に関するお問い合わせ**
>
> しょぼいカレンダー 管理者様
>
> 突然のご連絡失礼いたします。[会社名]の[氏名]と申します。
> アニメ作品の商用アプリを検討しており、作品名・放送開始日・話数・サブタイトルの情報を利用できればと考えております。
> アクセスは1秒に1回以下とし、更新分のみを取得します。
>
> 1. 取得したデータを自社データベースに保存し、商用アプリ内で表示することは可能でしょうか。
> 2. 可能な場合、必要な表記、費用、条件はございますか。
>
> なお、データの再配布や公開APIの提供は行いません。
> よろしくお願いいたします。
>
> [会社名・氏名・連絡先]

*Pregunta si se pueden guardar y mostrar sus datos en un producto comercial, y con qué condiciones.*

## 6. MADB

> **件名：「メディア芸術データベース」データセットの利用条件について**
>
> 国立アートリサーチセンター
> メディア芸術データベース ご担当者様
>
> 突然のご連絡失礼いたします。[会社名]の[氏名]と申します。
> GitHubで公開されているデータセット（mediaarts-db/dataset）を、商用のアニメ作品カタログで利用したいと考えております。
>
> 1. ウェブサイトの利用規約は、GitHubで公開されているデータセットにも適用されますか。
> 2. 第三者が提供元として記載されているデータについて、別途許諾が必要なものはありますか。
> 3. 2020年以降のアニメシリーズの情報を追加するご予定はありますか。
>
> 出典は規約に定められた形式で記載いたします。
> よろしくお願いいたします。
>
> [会社名・氏名・連絡先]

*Pregunta si las condiciones cubren los archivos de GitHub, los datos de terceros y si habrá obras posteriores a 2019.*

## 7. アニメ大全

> **件名：「アニメ大全」データの商用利用に関するご相談**
>
> アニメ大全 ご担当者様
>
> 突然のご連絡失礼いたします。[会社名]の[氏名]と申します。
> アニメ作品の商用アプリを準備しており、作品情報の正確性を高めるため、「アニメ大全」のデータ利用についてご相談したくご連絡いたしました。
>
> 1. 作品名、公開日、話数、制作会社などの情報を商用利用することは可能でしょうか。
> 2. 可能な場合、提供方法、費用、条件を教えていただけますでしょうか。
>
> ご検討のほど、よろしくお願いいたします。
>
> [会社名・氏名・連絡先]

*Pregunta si autorizan el uso comercial, cómo entregan los datos y a qué precio.*
