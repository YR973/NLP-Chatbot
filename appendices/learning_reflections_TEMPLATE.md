# Learning reflections (appendix) - TO BE WRITTEN BY EACH MEMBER

> Placeholder. The AI that prepared this repository did **not** write reflections for you, and must not. About 300 words each
> (spec Section 2.7): one gap in your knowledge, the resources you used, what you tried, and what decision changed as a result.
> Tip: your M1 learning plan named the gap; M2 is where you say what happened.

## Abdullah Al-Sharafi (data pipeline + evaluation harness)
At the start of this project, I thought preparing the documents would be fairly straightforward: extract the text, split it into chunks and pass it to the retriever. I now realise how much the quality of those early steps affects everything that follows. The football Laws PDF was a good example because its double-page layout made extraction more complicated than I expected. If the text order or page numbers were wrong, the chatbot could produce a confusing answer or an inaccurate citation even when the retrieval code was working correctly.

I had also expected splitting the text by Law headings and sections to be the best approach. It seemed more natural than cutting it into fixed-size chunks. However, the initial development experiments did not clearly support that assumption, and the selected configuration used fixed chunks with overlap. That taught me to be more willing to change an idea when the results do not support it.

Another thing I understand better now is that evaluation is not just about getting a higher score. Finding the right page and giving a complete answer are different achievements. Automatic checks can help identify problems, but they cannot fully judge whether an answer makes sense or includes all the necessary conditions.

The issue with scrambled PDF text was probably the clearest reminder to inspect the actual outputs. It also exposed a weakness in the evaluation process because the repair happened after the first test run. Keeping the original results was useful for transparency, but next time I would spend more time checking the extracted text before freezing the system. Overall, I learned to treat data preparation and evaluation as central parts of the chatbot, rather than steps around the main model.

## Yousef Roudani (retrieval)
Before this project, I understood the basic idea of TF-IDF, but I did not fully appreciate how easily differences in wording could affect retrieval. A user might describe a football scenario in everyday language, while the relevant rule uses a much more formal expression. The answer can be in the documents and still be missed because the question and passage do not share enough words.

Working through the retrieval approach helped me understand why combining methods can be useful. BM25 captures exact terms, while dense retrieval can help with similarities in meaning. Reciprocal rank fusion initially seemed like another technical detail, but its purpose became clearer once I understood that the two methods produce scores on different scales. Combining their rankings gives a way to use both without treating those scores as directly comparable.

I also gained a clearer understanding of reranking. The cross-encoder takes a smaller group of retrieved passages and examines each one alongside the question. That can improve their order, but it cannot fix everything. If the relevant passage never enters the candidate set, the reranker cannot bring it back.

One result that made me change my understanding was the effect of adding the simplified-rules document. I expected more relevant material to help, but overlapping passages sometimes competed with the main Laws document. Since the gold labels mainly pointed to the main source, interpreting that result required some care.

The biggest lesson for me was to look beyond the overall score and ask why a particular question failed. I now see retrieval as a series of choices that need evidence, rather than a problem solved simply by adding a more advanced model. Next time, I would spend more time examining missed paraphrases and checking whether apparently incorrect results contain valid alternative evidence.

## Omar Ahmed AL-Hamimi (response generation)
At first, I associated a good chatbot with one that could generate a fluent answer in its own words. Our initial plan included a local language model, so moving to extractive answers made me think more carefully about what mattered for this particular task. With football rules, being able to trace an answer back to the source is valuable, especially when a small condition can change the decision.

What surprised me was that quoting the source does not automatically produce a useful answer. A passage can be relevant but still leave out an exception or start halfway through an explanation. It can also sound convincing because it has a citation, while failing to answer the actual question. That helped me understand why response generation needs its own evaluation, even when retrieval performs reasonably well.

The experiments with answer length showed this clearly. Shorter answers looked cleaner and sometimes scored better against the reference wording, but they could lose important details. Including neighbouring sentences helped preserve conditions and list items, although it also made some responses longer than necessary. I learned that there is no simple rule that shorter or longer answers are always better.

I also came to appreciate the role of clarification. If a decision depends on the type of restart or another missing detail, asking one useful question can be better than choosing an interpretation. Similarly, a confidence threshold can help the chatbot decline, but setting it too high can cause it to reject questions it should answer.

My main takeaway is that a useful response needs more than fluent wording or a correct citation. It needs to address the situation and preserve the conditions that matter. In future, I would focus on cleaner sentence boundaries and clearer answers, while checking carefully that any improvement in readability does not introduce unsupported claims.