import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { Switch } from '@/components/ui/switch';
import { Progress } from '@/components/ui/progress';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { toast } from 'sonner';
import { BookOpen, Upload, FileText, Settings, MessageSquare, Star, LogOut, Loader2, Play, Pause, Square, Volume2 } from 'lucide-react';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const MainApp = () => {
  const navigate = useNavigate();
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [pdfFile, setPdfFile] = useState(null);
  const [textInput, setTextInput] = useState('');
  const [processedData, setProcessedData] = useState(null);
  const [starredSentences, setStarredSentences] = useState([]);
  const [readingProgress, setReadingProgress] = useState(0);
  const contentRef = useRef(null);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const speechSynthesisRef = useRef(null);
  
  // Accessibility settings
  const [fontSize, setFontSize] = useState('normal');
  const [theme, setTheme] = useState('default');
  const [dyslexiaFont, setDyslexiaFont] = useState(false);
  const [focusMode, setFocusMode] = useState(false);
  const [hoveredLine, setHoveredLine] = useState(null);
  
  // Chat state
  const [chatMessages, setChatMessages] = useState([]);
  const [chatInput, setChatInput] = useState('');
  const [isChatLoading, setIsChatLoading] = useState(false);
  const chatEndRef = useRef(null);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      navigate('/auth');
      return;
    }
    
    const userData = localStorage.getItem('user');
    if (userData) {
      setUser(JSON.parse(userData));
    }
    
    // Load preferences
    loadPreferences();
  }, [navigate]);

  useEffect(() => {
    if (contentRef.current) {
      contentRef.current.addEventListener('scroll', handleScroll);
    }
    return () => {
      if (contentRef.current) {
        contentRef.current.removeEventListener('scroll', handleScroll);
      }
    };
  }, [processedData]);

  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatMessages]);

  const handleScroll = () => {
    if (contentRef.current) {
      const { scrollTop, scrollHeight, clientHeight } = contentRef.current;
      const progress = (scrollTop / (scrollHeight - clientHeight)) * 100;
      setReadingProgress(Math.min(100, Math.max(0, progress)));
    }
  };

  const loadPreferences = () => {
    const prefs = localStorage.getItem('accessibility_prefs');
    if (prefs) {
      const parsed = JSON.parse(prefs);
      setFontSize(parsed.fontSize || 'normal');
      setTheme(parsed.theme || 'default');
      setDyslexiaFont(parsed.dyslexiaFont || false);
      setFocusMode(parsed.focusMode || false);
    }
  };

  const savePreferences = () => {
    const prefs = { fontSize, theme, dyslexiaFont, focusMode };
    localStorage.setItem('accessibility_prefs', JSON.stringify(prefs));
    toast.success('Preferences saved!');
  };

  const applyPreset = (preset) => {
    if (preset === 'reading') {
      setFontSize('large');
      setTheme('default');
      setFocusMode(false);
      toast.success('Reading mode applied');
    } else if (preset === 'exam') {
      setFontSize('normal');
      setTheme('high-contrast');
      setFocusMode(true);
      toast.success('Exam revision mode applied');
    }
    setTimeout(savePreferences, 100);
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    navigate('/auth');
  };

  const handlePdfUpload = async () => {
    if (!pdfFile) {
      toast.error('Please select a PDF file');
      return;
    }
    
    setIsLoading(true);
    const formData = new FormData();
    formData.append('file', pdfFile);
    
    try {
      const token = localStorage.getItem('token');
      const response = await axios.post(`${API}/process-pdf`, formData, {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'multipart/form-data'
        }
      });
      setProcessedData(response.data);
      setStarredSentences([]);
      setChatMessages([]);
      toast.success('PDF processed successfully!');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to process PDF');
    } finally {
      setIsLoading(false);
    }
  };

  const handleTextProcess = async () => {
    if (!textInput.trim()) {
      toast.error('Please enter some text');
      return;
    }
    
    setIsLoading(true);
    try {
      const token = localStorage.getItem('token');
      const response = await axios.post(`${API}/process-text`, 
        { text: textInput },
        {
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          }
        }
      );
      setProcessedData(response.data);
      setStarredSentences([]);
      setChatMessages([]);
      toast.success('Text processed successfully!');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to process text');
    } finally {
      setIsLoading(false);
    }
  };

  const toggleStarSentence = (sentence) => {
    if (starredSentences.includes(sentence)) {
      setStarredSentences(starredSentences.filter(s => s !== sentence));
    } else {
      setStarredSentences([...starredSentences, sentence]);
    }
  };

  const renderSentences = (text) => {
    const sentences = text.match(/[^.!?]+[.!?]+/g) || [text];
    return sentences.map((sentence, index) => {
      const isStarred = starredSentences.includes(sentence.trim());
      const isDimmed = focusMode && hoveredLine !== null && hoveredLine !== index;
      
      return (
        <span
          key={index}
          className={`sentence ${isStarred ? 'starred' : ''} ${isDimmed ? 'dimmed' : ''} focus-line`}
          onMouseEnter={() => setHoveredLine(index)}
          onMouseLeave={() => setHoveredLine(null)}
          onClick={() => toggleStarSentence(sentence.trim())}
        >
          {sentence}
          <span className={`star-icon ${isStarred ? 'starred' : ''}`}>
            {isStarred ? '★' : '☆'}
          </span>
        </span>
      );
    });
  };

  const handleTTS = (action) => {
    if (!processedData?.simplified_text) return;
    
    if (action === 'read') {
      if (isSpeaking && isPaused) {
        window.speechSynthesis.resume();
        setIsPaused(false);
        return;
      }
      
      const utterance = new SpeechSynthesisUtterance(processedData.simplified_text);
      utterance.rate = 0.9;
      utterance.onend = () => {
        setIsSpeaking(false);
        setIsPaused(false);
      };
      window.speechSynthesis.speak(utterance);
      setIsSpeaking(true);
      setIsPaused(false);
    } else if (action === 'pause') {
      window.speechSynthesis.pause();
      setIsPaused(true);
    } else if (action === 'stop') {
      window.speechSynthesis.cancel();
      setIsSpeaking(false);
      setIsPaused(false);
    }
  };

  const handleChat = async () => {
    if (!chatInput.trim() || !processedData) {
      toast.error('Please enter a question');
      return;
    }
    
    const userMessage = chatInput;
    setChatMessages([...chatMessages, { role: 'user', content: userMessage }]);
    setChatInput('');
    setIsChatLoading(true);
    
    try {
      const token = localStorage.getItem('token');
      const contextText = `${processedData.simplified_text}\n\nSummary: ${processedData.summary}\n\nKey Points: ${processedData.bullet_points.join('. ')}`;
      
      const response = await axios.post(`${API}/chat`,
        {
          question: userMessage,
          context_text: contextText
        },
        {
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          }
        }
      );
      
      setChatMessages(prev => [...prev, { role: 'assistant', content: response.data.answer }]);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to get AI response');
      setChatMessages(prev => [...prev, { role: 'assistant', content: 'Sorry, something went wrong. Please try again.' }]);
    } finally {
      setIsChatLoading(false);
    }
  };

  const getFontSizeClass = () => {
    switch(fontSize) {
      case 'large': return 'text-lg';
      case 'extra-large': return 'text-xl';
      default: return 'text-base';
    }
  };

  const getThemeClass = () => {
    return theme === 'high-contrast' ? 'bg-gray-900 text-white' : 'bg-white text-gray-900';
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex justify-between items-center">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-indigo-100 rounded-lg">
              <BookOpen className="h-6 w-6 text-indigo-600" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Accessible Learning Companion</h1>
              <p className="text-sm text-gray-600">Welcome, {user?.username}</p>
            </div>
          </div>
          <Button variant="outline" onClick={handleLogout} data-testid="logout-button">
            <LogOut className="h-4 w-4 mr-2" />
            Logout
          </Button>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column - Input & Settings */}
          <div className="lg:col-span-1 space-y-6">
            {/* Input Card */}
            <Card data-testid="input-card">
              <CardHeader>
                <CardTitle>Input</CardTitle>
                <CardDescription>Upload a PDF or paste text</CardDescription>
              </CardHeader>
              <CardContent>
                <Tabs defaultValue="pdf" className="w-full">
                  <TabsList className="grid w-full grid-cols-2">
                    <TabsTrigger value="pdf" data-testid="pdf-tab">PDF</TabsTrigger>
                    <TabsTrigger value="text" data-testid="text-tab">Text</TabsTrigger>
                  </TabsList>
                  
                  <TabsContent value="pdf" className="space-y-4">
                    <div className="space-y-2">
                      <Label htmlFor="pdf-upload">Upload PDF</Label>
                      <Input
                        id="pdf-upload"
                        data-testid="pdf-upload-input"
                        type="file"
                        accept=".pdf"
                        onChange={(e) => setPdfFile(e.target.files[0])}
                      />
                    </div>
                    <Button
                      onClick={handlePdfUpload}
                      disabled={isLoading || !pdfFile}
                      className="w-full"
                      data-testid="process-pdf-button"
                    >
                      {isLoading ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Processing...</> : <><Upload className="h-4 w-4 mr-2" />Process PDF</>}
                    </Button>
                  </TabsContent>
                  
                  <TabsContent value="text" className="space-y-4">
                    <div className="space-y-2">
                      <Label htmlFor="text-input">Paste Text</Label>
                      <Textarea
                        id="text-input"
                        data-testid="text-input-textarea"
                        placeholder="Paste your text here..."
                        rows={6}
                        value={textInput}
                        onChange={(e) => setTextInput(e.target.value)}
                      />
                    </div>
                    <Button
                      onClick={handleTextProcess}
                      disabled={isLoading || !textInput.trim()}
                      className="w-full"
                      data-testid="process-text-button"
                    >
                      {isLoading ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Processing...</> : <><FileText className="h-4 w-4 mr-2" />Process Text</>}
                    </Button>
                  </TabsContent>
                </Tabs>
              </CardContent>
            </Card>

            {/* Accessibility Settings */}
            <Card data-testid="accessibility-settings-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Settings className="h-5 w-5" />
                  Accessibility
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <Label>Font Size</Label>
                  <Select value={fontSize} onValueChange={setFontSize}>
                    <SelectTrigger data-testid="font-size-select">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="normal">Normal</SelectItem>
                      <SelectItem value="large">Large</SelectItem>
                      <SelectItem value="extra-large">Extra Large</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                
                <div className="space-y-2">
                  <Label>Theme</Label>
                  <Select value={theme} onValueChange={setTheme}>
                    <SelectTrigger data-testid="theme-select">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="default">Default</SelectItem>
                      <SelectItem value="high-contrast">High Contrast</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                
                <div className="flex items-center justify-between">
                  <Label htmlFor="dyslexia-font">Dyslexia-Friendly Font</Label>
                  <Switch
                    id="dyslexia-font"
                    data-testid="dyslexia-font-switch"
                    checked={dyslexiaFont}
                    onCheckedChange={setDyslexiaFont}
                  />
                </div>
                
                <div className="flex items-center justify-between">
                  <Label htmlFor="focus-mode">Focus Mode</Label>
                  <Switch
                    id="focus-mode"
                    data-testid="focus-mode-switch"
                    checked={focusMode}
                    onCheckedChange={setFocusMode}
                  />
                </div>
                
                <Separator />
                
                <div className="space-y-2">
                  <Label>Text-to-Speech</Label>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleTTS('read')}
                      disabled={!processedData || (isSpeaking && !isPaused)}
                      data-testid="tts-read-button"
                    >
                      <Play className="h-4 w-4" />
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleTTS('pause')}
                      disabled={!isSpeaking || isPaused}
                      data-testid="tts-pause-button"
                    >
                      <Pause className="h-4 w-4" />
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleTTS('stop')}
                      disabled={!isSpeaking}
                      data-testid="tts-stop-button"
                    >
                      <Square className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
                
                <Separator />
                
                <div className="space-y-2">
                  <Label>Presets</Label>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => applyPreset('reading')}
                      data-testid="reading-mode-button"
                      className="flex-1"
                    >
                      Reading Mode
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => applyPreset('exam')}
                      data-testid="exam-mode-button"
                      className="flex-1"
                    >
                      Exam Mode
                    </Button>
                  </div>
                </div>
                
                <Button
                  onClick={savePreferences}
                  className="w-full"
                  variant="default"
                  data-testid="save-preferences-button"
                >
                  Save Preferences
                </Button>
              </CardContent>
            </Card>

            {/* Important Points */}
            {starredSentences.length > 0 && (
              <Card data-testid="important-points-card">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Star className="h-5 w-5 text-yellow-500" />
                    Important Points
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <ScrollArea className="h-48">
                    <div className="space-y-2">
                      {starredSentences.map((sentence, index) => (
                        <div key={index} className="p-2 bg-yellow-50 rounded text-sm border border-yellow-200">
                          {sentence}
                        </div>
                      ))}
                    </div>
                  </ScrollArea>
                </CardContent>
              </Card>
            )}
          </div>

          {/* Middle Column - Processed Content */}
          <div className="lg:col-span-2 space-y-6">
            {processedData ? (
              <>
                {/* Reading Progress */}
                <Card data-testid="reading-progress-card">
                  <CardContent className="pt-6">
                    <div className="space-y-2">
                      <div className="flex justify-between text-sm">
                        <span className="font-medium">Reading Progress</span>
                        <span className="text-gray-600">You have read {Math.round(readingProgress)}% of this text</span>
                      </div>
                      <Progress value={readingProgress} className="h-2" />
                    </div>
                  </CardContent>
                </Card>

                {/* Processed Text Sections */}
                <Card data-testid="simplified-text-card">
                  <CardHeader>
                    <CardTitle>Simplified Text</CardTitle>
                    <CardDescription>Click on sentences to mark them as important</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ScrollArea className={`h-96 p-4 rounded ${getThemeClass()} ${dyslexiaFont ? 'dyslexia-font' : ''}`} ref={contentRef}>
                      <div className={getFontSizeClass()}>
                        {renderSentences(processedData.simplified_text)}
                      </div>
                    </ScrollArea>
                  </CardContent>
                </Card>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <Card data-testid="bullet-points-card">
                    <CardHeader>
                      <CardTitle>Key Points</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <ScrollArea className="h-64">
                        <ul className="space-y-2">
                          {processedData.bullet_points.map((point, index) => (
                            <li key={index} className="flex gap-2">
                              <span className="text-indigo-600 font-bold">•</span>
                              <span className="text-sm">{point}</span>
                            </li>
                          ))}
                        </ul>
                      </ScrollArea>
                    </CardContent>
                  </Card>

                  <Card data-testid="summary-card">
                    <CardHeader>
                      <CardTitle>Summary</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <ScrollArea className="h-64">
                        <p className="text-sm leading-relaxed">{processedData.summary}</p>
                      </ScrollArea>
                    </CardContent>
                  </Card>
                </div>

                {processedData.difficult_words.length > 0 && (
                  <Card data-testid="glossary-card">
                    <CardHeader>
                      <CardTitle>Glossary</CardTitle>
                      <CardDescription>Difficult words explained</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        {processedData.difficult_words.map((item, index) => (
                          <div key={index} className="p-3 bg-blue-50 rounded border border-blue-200">
                            <div className="font-semibold text-blue-900">{item.word}</div>
                            <div className="text-sm text-blue-700">→ {item.simple}</div>
                            <div className="text-xs text-gray-600 mt-1">{item.explanation}</div>
                          </div>
                        ))}
                      </div>
                    </CardContent>
                  </Card>
                )}

                {/* AI Chat */}
                <Card data-testid="chat-card">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <MessageSquare className="h-5 w-5" />
                      Chat About This Document
                    </CardTitle>
                    <CardDescription>Ask questions about the content</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <ScrollArea className="h-64 border rounded p-4">
                      <div className="space-y-4">
                        {chatMessages.length === 0 && (
                          <div className="text-center text-gray-500 text-sm">Ask a question to start the conversation</div>
                        )}
                        {chatMessages.map((msg, index) => (
                          <div
                            key={index}
                            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                            data-testid={`chat-message-${msg.role}`}
                          >
                            <div className={`max-w-[80%] p-3 rounded-lg ${
                              msg.role === 'user'
                                ? 'bg-indigo-600 text-white'
                                : 'bg-gray-100 text-gray-900'
                            }`}>
                              <p className="text-sm">{msg.content}</p>
                            </div>
                          </div>
                        ))}
                        {isChatLoading && (
                          <div className="flex justify-start">
                            <div className="bg-gray-100 text-gray-900 p-3 rounded-lg">
                              <Loader2 className="h-4 w-4 animate-spin" />
                            </div>
                          </div>
                        )}
                        <div ref={chatEndRef} />
                      </div>
                    </ScrollArea>
                    <div className="flex gap-2">
                      <Input
                        placeholder="Ask a question..."
                        value={chatInput}
                        onChange={(e) => setChatInput(e.target.value)}
                        onKeyPress={(e) => e.key === 'Enter' && handleChat()}
                        disabled={isChatLoading}
                        data-testid="chat-input"
                      />
                      <Button
                        onClick={handleChat}
                        disabled={isChatLoading || !chatInput.trim()}
                        data-testid="chat-send-button"
                      >
                        Send
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              </>
            ) : (
              <Card className="h-96 flex items-center justify-center">
                <div className="text-center space-y-4">
                  <div className="flex justify-center">
                    <div className="p-4 bg-indigo-100 rounded-full">
                      <BookOpen className="h-12 w-12 text-indigo-600" />
                    </div>
                  </div>
                  <div>
                    <h3 className="text-xl font-semibold text-gray-900">No Content Yet</h3>
                    <p className="text-gray-600 mt-2">Upload a PDF or paste text to get started</p>
                  </div>
                </div>
              </Card>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default MainApp;