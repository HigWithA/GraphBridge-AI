/* Narrow adapter for the x86_64 llama.cpp dylibs bundled with the tested
 * Ollama build. The oversized ABI parameter buffers depend on that build.
 * For other platforms or Ollama releases, use run.py --backend ollama.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    uint32_t words[128];
} Parameters;

typedef struct {
    int count;
    void *tokens, *embeddings, *positions, *sequence_counts, *sequences, *logits;
} Batch;

extern void llama_backend_init(void);
extern void *ggml_backend_load(const char *);
extern Parameters llama_model_default_params(void);
extern Parameters llama_context_default_params(void);
extern void *llama_model_load_from_file(const char *, Parameters);
extern void *llama_init_from_model(void *, Parameters);
extern void *llama_model_get_vocab(void *);
extern void *llama_get_memory(void *);
extern void *llama_sampler_init_greedy(void);
extern void llama_memory_clear(void *, bool);
extern int llama_tokenize(void *, const char *, int, int *, int, bool, bool);
extern int llama_token_to_piece(void *, int, char *, int, int, bool);
extern Batch llama_batch_get_one(int *, int);
extern int llama_decode(void *, Batch);
extern int llama_sampler_sample(void *, void *, int);
extern bool llama_vocab_is_eog(void *, int);

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "Usage: %s MODEL_GGUF CPU_BACKEND\n", argv[0]);
        return 1;
    }
    llama_backend_init();
    if (!ggml_backend_load(argv[2])) return 1;
    Parameters model_parameters = llama_model_default_params();
    Parameters context_parameters = llama_context_default_params();
    context_parameters.words[0] = 1024; /* n_ctx in the tested build */
    void *model = llama_model_load_from_file(argv[1], model_parameters);
    if (!model) return 1;
    void *context = llama_init_from_model(model, context_parameters);
    if (!context) return 2;
    void *vocab = llama_model_get_vocab(model);
    void *sampler = llama_sampler_init_greedy();

    char line[8192], prompt[10000], piece[256];
    int tokens[1024];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\n")] = '\0';
        snprintf(prompt, sizeof prompt, "<|turn>user\n%s<turn|>\n<|turn>model\n", line);
        llama_memory_clear(llama_get_memory(context), true);
        int count = llama_tokenize(vocab, prompt, (int)strlen(prompt), tokens, 1024, true, true);
        if (count < 1 || llama_decode(context, llama_batch_get_one(tokens, count))) return 3;
        for (int i = 0; i < 8; i++) {
            int token = llama_sampler_sample(sampler, context, -1);
            if (llama_vocab_is_eog(vocab, token)) break;
            int size = llama_token_to_piece(vocab, token, piece, sizeof piece, 0, false);
            for (int j = 0; j < size; j++) {
                putchar(piece[j] == '\n' ? ' ' : piece[j]);
            }
            if (llama_decode(context, llama_batch_get_one(&token, 1))) return 4;
        }
        putchar('\n');
        fflush(stdout);
    }
    return 0;
}
