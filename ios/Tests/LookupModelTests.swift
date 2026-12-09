import XCTest
@testable import Learn

/// A scripted server for the lookup sheet: each call takes the next canned reply.
final class FakeLookupAPI: LookupAPI {
    var lookups: [Result<Lookup, Error>] = []
    var accepts: [Result<VocabCard, Error>] = []
    var heard: [Result<String, Error>] = []
    var calls: [String] = []

    func lookup(_ book: Int, word: String, session: Int?) async throws -> Lookup {
        calls.append("lookup \(book) \(word)\(session.map { " in session \($0)" } ?? "")")
        return try lookups.removeFirst().get()
    }
    func accept(_ lookup: Int, definition: String?) async throws -> VocabCard {
        calls.append("accept \(lookup) \(definition ?? "-")")
        return try accepts.removeFirst().get()
    }
    func transcribe(wav: Data) async throws -> String {
        calls.append("transcribe")
        return try heard.removeFirst().get()
    }
}

func found(_ id: Int, _ word: String, sentence: String? = nil) -> Lookup {
    Lookup(lookupId: id, word: word, meaning: "the meaning of \(word)", sentence: sentence,
           chapter: sentence.map { _ in "Vol. I, ch. 1" })
}

func made(_ id: Int) -> Result<VocabCard, Error> { .success(VocabCard(cardId: id, prompt: "w", answer: "a")) }

@MainActor
final class LookupModelTests: XCTestCase {
    func model(_ api: FakeLookupAPI, session: Int? = nil) -> LookupModel {
        LookupModel(api: api, book: 2, session: session, recorder: FakeRecorder())
    }

    /// Typed, looked up, made a card as it came: the meaning isn't sent back as an edit.
    func testLookUpAndMakeACard() async {
        let api = FakeLookupAPI()
        api.lookups = [.success(found(4, "entail"))]
        api.accepts = [made(9)]
        let m = model(api)
        m.word = " Entail "
        await m.lookUp()
        XCTAssertEqual(m.result?.word, "entail")
        XCTAssertEqual(m.definition, "the meaning of entail")
        let closes = await m.makeCard()
        XCTAssertTrue(closes)
        XCTAssertEqual(m.made, ["entail"])
        XCTAssertEqual(api.calls, ["lookup 2 Entail", "accept 4 -"])
    }

    /// His edit goes on the back in place of the meaning.
    func testAnEditedDefinitionIsSent() async {
        let api = FakeLookupAPI()
        api.lookups = [.success(found(4, "entail"))]
        api.accepts = [made(9)]
        let m = model(api)
        m.word = "entail"
        await m.lookUp()
        m.definition = "  settle land on a fixed line of heirs "
        _ = await m.makeCard()
        XCTAssertEqual(api.calls.last, "accept 4 settle land on a fixed line of heirs")
    }

    /// At a break, each card clears the sheet for the next word and adds to the list.
    func testABatchClearsForTheNextWord() async {
        let api = FakeLookupAPI()
        api.lookups = [.success(found(4, "tolerable", sentence: "S")), .success(found(5, "felicity"))]
        api.accepts = [made(9), made(10)]
        let m = model(api, session: 7)
        for w in ["tolerable", "felicity"] {
            m.word = w
            await m.lookUp()
            let ok = await m.makeCard()
            XCTAssertTrue(ok)
            XCTAssertEqual(m.word, "")
            XCTAssertNil(m.result)
        }
        XCTAssertEqual(m.made, ["tolerable", "felicity"])
        // At a break: only chapters he has finished, never the next section's.
        XCTAssertEqual(api.calls.filter { $0.hasPrefix("lookup") },
                       ["lookup 2 tolerable in session 7", "lookup 2 felicity in session 7"])
    }

    /// The book already has a card for the word (409 with its card): said so, nothing
    /// made, and a second tap sends nothing.
    func testAWordThatAlreadyHasACard() async {
        let api = FakeLookupAPI()
        api.lookups = [.success(found(4, "entail"))]
        api.accepts = [.failure(APIError.exists(9))]
        let m = model(api)
        m.word = "entail"
        await m.lookUp()
        let closes = await m.makeCard()
        XCTAssertFalse(closes)
        XCTAssertTrue(m.duplicate)
        XCTAssertNil(m.error)
        XCTAssertEqual(m.made, [])
        _ = await m.makeCard()
        XCTAssertEqual(api.calls.filter { $0.hasPrefix("accept") }.count, 1)
        m.another()
        XCTAssertFalse(m.duplicate)
        XCTAssertNil(m.result)
        XCTAssertEqual(m.word, "")
    }

    /// A failed lookup keeps the word to try again; editing the word drops a result.
    func testAFailedLookupKeepsTheWord() async {
        let api = FakeLookupAPI()
        api.lookups = [.failure(APIError.status(500, "internal error: the model gave no meaning")),
                       .success(found(4, "entail"))]
        let m = model(api)
        m.word = "blorft"
        await m.lookUp()
        XCTAssertEqual(m.error, "Couldn't look up “blorft”. Try again.")  // not the server's text
        XCTAssertEqual(m.word, "blorft")
        m.word = "entail"
        XCTAssertNil(m.error)
        await m.lookUp()
        XCTAssertNotNil(m.result)
        m.word = "entails"
        XCTAssertNil(m.result)
    }

    /// Said, not typed: Whisper's word without its full stop; silence and failures say so.
    func testSayingAWord() async {
        let api = FakeLookupAPI()
        api.heard = [.success(" Caprice."), .success(""), .failure(URLError(.timedOut))]
        let m = model(api)
        await m.toggleMic()
        XCTAssertEqual(m.mic, .recording)
        await m.toggleMic()
        XCTAssertEqual(m.word, "Caprice")
        XCTAssertEqual(m.mic, .idle)
        await m.transcribe(Data(count: 4))
        XCTAssertEqual(m.micNote, "Didn't catch anything. Try again.")
        XCTAssertEqual(m.word, "Caprice")
        await m.transcribe(Data(count: 4))
        XCTAssertEqual(m.error, "Couldn't write that out. Try again, or type it.")
        XCTAssertEqual(m.word, "Caprice")
    }

    /// Closing the sheet mid-recording frees the microphone.
    func testClosingStopsTheRecording() async {
        let rec = FakeRecorder()
        let m = LookupModel(api: FakeLookupAPI(), book: 2, recorder: rec)
        await m.toggleMic()
        m.stop()
        XCTAssertEqual(rec.stops, 1)
        XCTAssertEqual(m.mic, .idle)
    }
}
