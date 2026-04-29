;; Modified src/loop.metta for Ollama Integration 
;; ===================================================================
;; This file shows how to modify the existing loop.metta to support
;; Ollama-served open-source models (TinyLLaMA, Phi-3 Mini, Gemma, etc.)
;;
;; INSTALLATION:
;; 1. Copy this over the original src/loop.metta in your OmegaClaw repo
;; 2. Ensure lib_llm_ext_ollama.py is in the same directory as lib_llm_ext.py
;; 3. Update requirements.txt to include: requests, ollama, sentence-transformers
;; 4. Start Ollama: ollama serve
;; 5. For 7GB RAM: ollama pull tinyllama
;;    For better reasoning: ollama pull phi:3-mini-4k-instruct
;; 6. Test: curl http://localhost:11434/api/generate ...

;; Configure loop parameters at runtime:
(= (maxNewInputLoops) (empty))
(= (maxWakeLoops) (empty))
(= (sleepInterval) (empty))
(= (LLM) (empty))
(= (provider) (empty))
(= (maxOutputToken) (empty))
(= (reasoningMode) (empty))
(= (wakeupInterval) (empty))
(= (spamShield) (empty))

(= (initLoop)
   (progn (configure maxNewInputLoops 50)
          (configure maxWakeLoops 1)
          (configure spamShield True)
          (configure sleepInterval 1)
          (configure LLM tinyllama)
        
          (configure provider Ollama)
          (configure maxOutputToken 6000)
          (configure reasoningMode medium)
          (configure wakeupInterval 600)
          (change-state! &prevmsg "")
          (change-state! &lastresults "")
          (change-state! &loops (maxNewInputLoops))))

;; Build context prompt for the LLM
(= (getContext)
   (string-safe (py-str ("PROMPT: " (getPrompt) " SKILLS: " (getSkills)
                         " OUTPUT_FORMAT: Up to 5 lines, do not wrap quotes around args, do not use variables:" (newline)
                         " toolName1 arg1" (newline)
                         " toolName2 arg2" (newline)
                         " toolName3 arg3" (newline)
                         " toolName4 arg4" (newline)
                         " toolName5 arg5" (newline)
                         " LAST_SKILL_USE_RESULTS: " (last_chars (get-state &lastresults) (maxFeedback)) " HISTORY: " (getHistory) " TIME: " (get_time_as_string)))))

;; Error handler
(= (HandleError $msg $cmd $sexpr)
   (case $sexpr (((Error $a $b) (let $new (append (get-state &error) (($msg $cmd)))
                                          (change-state! &error $new)))
                 ($else $sexpr))))

;; Main agent loop entry point
(= (omegaclaw)
   (omegaclaw 1))

;; Recursive loop function - performs one agent turn per iteration
(= (omegaclaw $k)
   (progn (if (== $k 1) (progn (initLoop)
                               (initMemory)
                               (initChannels))
                        (change-state! &loops (- (get-state &loops) 1)))
          (let $prompt (getContext)
               (progn (println! (---------iteration $k))
                      (let* (($msgrcv (string-safe (repr (receive))))
                             ($msgnew (prog1 (and (> (string_length $msgrcv) 0) (!= $msgrcv (get-state &prevmsg)))
                                             (if (> (string_length $msgrcv) 0) (change-state! &prevmsg $msgrcv) _)))
                             ($msg (get-state &prevmsg))
                             ($_ (if (and (> $k 1) $msgnew)
                                     (change-state! &loops (maxNewInputLoops)) _)))
                            (if (> (get-state &loops) 0)
                                (let* (($lastmessage (if $msgnew (HUMAN-MSG: $msg) (if (spamShield) " DO NOT RE-SEND OR SPAM!" "")))
                                       ($_ (change-state! &nextWakeAt (+ (get_time) (wakeupInterval))))
                                       ($_ (println! $lastmessage))
                                       ($send (py-str ($prompt $lastmessage)))
                                       ($_ (println! (CHARS_SENT: (string_length $send) $send)))
                                       ; MODIFIED: LLM dispatch for Ollama
                                       ($respi (if (== (provider) OpenAI)
                                                   (useGPT (LLM) (maxOutputToken) (reasoningMode) $send)
                                                   (if (== (provider) Anthropic)
                                                       (py-call (lib_llm_ext.useClaude $send))
                                                       (if (== (provider) Ollama)
                                                           (py-call (lib_llm_ext_ollama.usePhiLocal $send))
                                                           (py-call (lib_llm_ext.useMiniMax $send))))))
                                       ($resp (py-call (helper.balance_parentheses $respi)))
                                       ($response (if (== "(" (first_char $resp)) $resp (progn (println! $resp) (repr (REMEMBER:OUTPUT_NOTHING_ELSE_THAN: ((skill arg) ...))))))
                                       ($sexpr (catch (sread $response)))
                                       ($_ (change-state! &error ()))
                                       ($_ (if (not (== $sexpr ())) (println! (RESPONSE: $sexpr)) _))
                                       ($results (RESULTS: (collapse (let $s (superpose $sexpr) (COMMAND_RETURN: ($s (HandleError SINGLE_COMMAND_FORMAT_ERROR_NOTHING_WAS_DONE_PLEASE_FIX_AND_RETRY $s (catch (let $R (eval $s) (py-call (helper.normalize_string $R)))))))))))
                                       ($_ (println! $results)))
                                      (progn (if (or $msgnew  (not (== $sexpr ()))) (addToHistory $msg $response $sexpr $msgnew) _)
                                             (change-state! &lastresults (string-safe (repr $results)))))
                                (if (> (get_time) (get-state &nextWakeAt))
                                    (change-state! &loops (+ 1 (maxWakeLoops))) _)))
                      (sleep (sleepInterval))
                      (omegaclaw (+ 1 $k))))))
